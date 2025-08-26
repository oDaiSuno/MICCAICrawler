#!/usr/bin/env python3
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union

from bs4 import BeautifulSoup


class PaperExtractor:
    def __init__(self, input_dir: str = "2021/htmls", output_dir: str = "2021/articles"):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        # Try multiple selectors for title extraction
        selectors = [
            'h1 span[style*="color:#1040a7"] b',  # Original selector
            'div.post-title h1 span[style*="color:#1040a7"] b',  # New format
            'meta[property="og:title"]',
            'title'
        ]
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                return element.get('content') if element.name == 'meta' else element.get_text().strip()
        return None

    def extract_authors(self, soup: BeautifulSoup) -> List[str]:
        authors = []
        
        # Look for authors section in the new format
        author_section = soup.find('h1', id='author-id')
        if author_section:
            # Get the next paragraph after the "Authors" heading
            next_p = author_section.find_next_sibling('p')
            if next_p:
                author_text = next_p.get_text().strip()
                # Split by commas and clean up
                authors = [author.strip() for author in author_text.split(',') if author.strip()]
                return authors
        
        # Fallback to original method
        author_elements = soup.select('a[href*="/tags#"]')
        for elem in author_elements:
            author = elem.get_text().strip()
            if author and author not in authors:
                authors.append(author)
        
        if not authors:
            meta_author = soup.select_one('meta[name="author"]')
            if meta_author:
                content = meta_author.get('content', '')
                authors = [a.strip() for a in re.split(r',|and', content) if a.strip()]
        
        return authors

    def extract_abstract(self, soup: BeautifulSoup) -> Optional[str]:
        abstract_section = soup.find('h1', id='abstract-id')
        if abstract_section:
            next_element = abstract_section.find_next_sibling('p')
            if next_element:
                return re.sub(r'\s+', ' ', next_element.get_text()).strip()
        return None

    def extract_links(self, soup: BeautifulSoup) -> Dict[str, Optional[str]]:
        links = {
            'main_paper': None,
            'supplementary': None,
            'springer_link': None,
            'shared_link': None,
            'doi': None
        }
        
        link_section = soup.find('h1', id='link-id')
        if link_section:
            # Process all paragraphs after the link section
            next_elements = link_section.find_next_siblings(['p', 'h1'])
            for elem in next_elements:
                if elem.name == 'h1':
                    break
                
                text = elem.get_text().lower()
                link_elem = elem.find('a')
                if link_elem:
                    url = link_elem.get('href')
                    
                    if 'doi:' in text:
                        links['doi'] = url
                    elif 'sharedit' in text:
                        links['shared_link'] = url
                    elif 'paper.pdf' in text:
                        links['main_paper'] = url
                    elif 'supp' in text or 'supplementary' in text:
                        links['supplementary'] = url
                    elif 'springerlink' in text:
                        links['springer_link'] = url
        
        return links

    def extract_code_repository(self, soup: BeautifulSoup) -> Optional[str]:
        code_section = soup.find('h1', id='code-id')
        if code_section:
            next_elem = code_section.find_next_sibling('p')
            if next_elem:
                link = next_elem.find('a')
                if link:
                    return link.get('href')
        return None

    def extract_dataset_links(self, soup: BeautifulSoup) -> List[str]:
        dataset_section = soup.find('h1', id='dataset-id')
        if dataset_section:
            next_elem = dataset_section.find_next_sibling('p')
            if next_elem:
                return [a.get('href') for a in next_elem.find_all('a') if a.get('href')]
        return []

    def extract_reviews(self, soup: BeautifulSoup) -> List[Dict]:
        reviews = []
        review_section = soup.find('h1', id='review-id')
        if not review_section:
            return reviews

        # Look for review subsections (h3 elements with "Review #")
        review_headers = soup.find_all('h3', string=re.compile(r'Review #\d+'))
        
        for header in review_headers:
            review = self._extract_single_review_new_format(header)
            if review:
                reviews.append(review)
        
        return reviews

    def _extract_single_review_new_format(self, review_header) -> Dict:
        review = {'reviewer_id': review_header.get_text().strip()}
        
        # Navigate through the list items after the header
        current = review_header.find_next_sibling()
        while current and current.name != 'h3':
            if current.name == 'ul':
                for li in current.find_all('li'):
                    strong = li.find('strong')
                    if strong:
                        question = strong.get_text().strip()
                        
                        # Find the blockquote or text after the strong element
                        blockquote = li.find('blockquote')
                        if blockquote:
                            answer = re.sub(r'\s+', ' ', blockquote.get_text()).strip()
                        else:
                            # If no blockquote, get text after the strong tag
                            answer_text = li.get_text()
                            if strong.get_text() in answer_text:
                                answer = answer_text.replace(strong.get_text(), '').strip()
                            else:
                                answer = answer_text.strip()
                        
                        # Map questions to standardized keys
                        self._map_review_question(review, question, answer)
            
            current = current.find_next_sibling()
            if current and current.name == 'h3' and 'Review #' in current.get_text():
                break
        
        return review

    def _map_review_question(self, review: Dict, question: str, answer: str):
        """Map review questions to standardized keys"""
        question_lower = question.lower()
        
        if 'contribution' in question_lower or 'describe the contribution' in question_lower:
            review['contribution'] = answer
        elif 'strengths' in question_lower or 'main strengths' in question_lower:
            review['strengths'] = answer
        elif 'weaknesses' in question_lower or 'main weaknesses' in question_lower:
            review['weaknesses'] = answer
        elif 'rate the paper' in question_lower or 'rating' in question_lower:
            review['rating'] = answer
        elif 'confidence' in question_lower:
            review['confidence'] = answer
        elif 'justify your recommendation' in question_lower or 'recommendation' in question_lower:
            review['recommendation'] = answer
        elif 'clarity and organization' in question_lower:
            review['clarity'] = answer
        elif 'reproducibility' in question_lower:
            review['reproducibility'] = answer
        elif 'detailed and constructive comments' in question_lower:
            review['detailed_comments'] = answer
        elif 'overall opinion' in question_lower:
            review['overall_opinion'] = answer
        elif 'ranking' in question_lower and 'stack' in question_lower:
            review['ranking_in_stack'] = answer
        elif 'number of papers' in question_lower and 'stack' in question_lower:
            review['papers_in_stack'] = answer
        elif 'post rebuttal' in question_lower:
            review['post_rebuttal_opinion'] = answer

    def extract_author_feedback(self, soup: BeautifulSoup) -> Optional[str]:
        feedback_section = soup.find('h1', id='authorFeedback-id')
        if feedback_section:
            blockquote = feedback_section.find_next_sibling('blockquote')
            if blockquote:
                return re.sub(r'\s+', ' ', blockquote.get_text()).strip()
        return None

    def extract_meta_reviews(self, soup: BeautifulSoup) -> List[Dict]:
        meta_reviews = []
        
        # Look for primary meta-review
        primary_section = soup.find('h1', id='metareview-id')
        if primary_section:
            meta_review = self._extract_single_meta_review(primary_section, "Primary Meta-Review")
            if meta_review:
                meta_reviews.append(meta_review)
        
        # Look for post-rebuttal meta-reviews
        postrebuttal_section = soup.find('h1', id='postrebuttal-id')
        if postrebuttal_section:
            # Find all h2 headers with "Meta-review #"
            meta_headers = soup.find_all('h2', string=re.compile(r'Meta-review #?\d*'))
            for header in meta_headers:
                meta_review = self._extract_single_meta_review(header, header.get_text().strip())
                if meta_review:
                    meta_reviews.append(meta_review)
        
        return meta_reviews

    def _extract_single_meta_review(self, section_header, review_type: str) -> Dict:
        meta_review = {
            'type': review_type,
            'recommendation': None,
            'assessment': None,
            'rating': None,
            'ranking': None
        }
        
        current = section_header.find_next_sibling()
        while current and current.name != 'h1' and current.name != 'h2':
            if current.name == 'ul':
                for li in current.find_all('li'):
                    strong = li.find('strong')
                    if strong:
                        question = strong.get_text().strip()
                        blockquote = li.find('blockquote')
                        if blockquote:
                            answer = blockquote.get_text().strip()
                            
                            question_lower = question.lower()
                            if 'assessment' in question_lower or 'provide your assessment' in question_lower:
                                meta_review['assessment'] = answer
                            elif 'final rating' in question_lower:
                                meta_review['rating'] = answer
                            elif 'ranking' in question_lower or 'rank' in question_lower:
                                meta_review['ranking'] = answer
            
            current = current.find_next_sibling()
            if current and (current.name == 'h1' or (current.name == 'h2' and 'Meta-review' in current.get_text())):
                break
        
        return meta_review

    def extract_bibtex(self, soup: BeautifulSoup) -> Optional[str]:
        bibtex_section = soup.find('h1', id='bibtex-id')
        if bibtex_section:
            code_block = bibtex_section.find_next_sibling('pre')
            if code_block:
                return code_block.get_text().strip()
        return None

    def generate_paper_id(self, title: str, authors: List[str]) -> str:
        if title:
            title_part = re.sub(r'[^\w\s]', '', title).replace(' ', '_')
            return f"{title_part}".lower()
        else:
            return "untitled_paper"

    def extract_paper_info(self, html_content: str) -> Dict:
        soup = BeautifulSoup(html_content, 'lxml')
        
        title = self.extract_title(soup)
        authors = self.extract_authors(soup)
        
        paper_info = {
            'paper_id': self.generate_paper_id(title, authors),
            'title': title,
            'authors': authors,
            'abstract': self.extract_abstract(soup),
            'links': self.extract_links(soup),
            'code_repository': self.extract_code_repository(soup),
            'dataset_links': self.extract_dataset_links(soup),
            'reviews': self.extract_reviews(soup),
            'author_feedback': self.extract_author_feedback(soup),
            'meta_reviews': self.extract_meta_reviews(soup),
            'bibtex': self.extract_bibtex(soup),
            'extraction_timestamp': datetime.now().isoformat()
        }
        
        return paper_info

    def process_single_file(self, html_file: Path) -> bool:
        try:
            with open(html_file, 'r', encoding='utf-8') as f:
                html_content = f.read()
            
            paper_info = self.extract_paper_info(html_content)
            
            output_file = self.output_dir / f"{paper_info['paper_id']}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(paper_info, f, indent=2, ensure_ascii=False)
            
            print(f"已处理: {html_file.name} -> {output_file.name}")
            return True
            
        except Exception as e:
            print(f"处理文件 {html_file.name} 时出错: {str(e)}")
            return False

    def process_all_files(self) -> None:
        html_files = list(self.input_dir.glob('*.html'))
        if not html_files:
            print(f"在 {self.input_dir} 目录中未找到HTML文件")
            return
        
        success_count = 0
        for html_file in html_files:
            if self.process_single_file(html_file):
                success_count += 1
        
        print(f"\n处理完成: {success_count}/{len(html_files)} 个文件成功处理")


def main():
    extractor = PaperExtractor()
    extractor.process_all_files()


if __name__ == "__main__":
    main()