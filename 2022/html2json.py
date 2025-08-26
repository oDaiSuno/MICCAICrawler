#!/usr/bin/env python3
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union

from bs4 import BeautifulSoup


class PaperExtractor:
    def __init__(self, input_dir: str = "2022/htmls", output_dir: str = "2022/articles"):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        selectors = [
            'h1 span[style*="color:#1040a7"] b',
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
            next_element = abstract_section.find_next_sibling()
            if next_element and next_element.name == 'p':
                return re.sub(r'\s+', ' ', next_element.get_text()).strip()
        return None

    def extract_links(self, soup: BeautifulSoup) -> Dict[str, Optional[str]]:
        links = {
            'main_paper': None,
            'supplementary': None,
            'springer_link': None,
            'shared_link': None
        }
        
        link_section = soup.find('h1', id='link-id')
        if link_section:
            next_elements = link_section.find_next_siblings(['p', 'h1'])
            for elem in next_elements:
                if elem.name == 'h1':
                    break
                text = elem.get_text()
                link_elem = elem.find('a')
                if link_elem:
                    url = link_elem.get('href')
                    if 'paper.pdf' in text.lower():
                        links['main_paper'] = url
                    elif 'supp' in text.lower() or 'supplementary' in text.lower():
                        links['supplementary'] = url
                    elif 'springerlink' in text.lower() or 'doi' in text.lower():
                        links['springer_link'] = url
                    elif 'sharedit' in text.lower():
                        links['shared_link'] = url
        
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

        current = review_section.find_next_sibling()
        while current and (current.name != 'hr' or not current.find_next_sibling('h1', id='authorFeedback-id')):
            if current.name == 'h3' and 'Review #' in current.get_text():
                review = self._extract_single_review(current)
                if review:
                    reviews.append(review)
            current = current.find_next_sibling()
        
        return reviews

    def _extract_single_review(self, review_header) -> Dict:
        review = {'reviewer_id': review_header.get_text().strip()}
        
        mapping = {
            'contribution': 'Please describe the contribution',
            'strengths': 'Please list the main strengths',
            'weaknesses': 'Please list the main weaknesses',
            'rating': 'Rate the paper on a scale',
            'confidence': 'Reviewer confidence',
            'recommendation': 'Please justify your recommendation',
            'post_rebuttal_opinion': '[Post rebuttal] After reading',
            'post_rebuttal_justification': '[Post rebuttal] Please justify'
        }
        
        current = review_header.find_next_sibling()
        while current and not (current.name == 'h3' and 'Review #' in current.get_text()):
            if current.name == 'ul':
                for li in current.find_all('li'):
                    strong = li.find('strong')
                    if strong:
                        question = strong.get_text()
                        blockquote = li.find('blockquote')
                        if blockquote:
                            answer = re.sub(r'\s+', ' ', blockquote.get_text()).strip()
                            for key, pattern in mapping.items():
                                if pattern in question:
                                    review[key] = answer
                                    break
            current = current.find_next_sibling()
            if current and current.name == 'p' and current.get_text().strip() == '':
                break
        
        return review

    def extract_author_feedback(self, soup: BeautifulSoup) -> Optional[str]:
        feedback_section = soup.find('h1', id='authorFeedback-id')
        if feedback_section:
            blockquote = feedback_section.find_next_sibling('blockquote')
            if blockquote:
                return re.sub(r'\s+', ' ', blockquote.get_text()).strip()
        return None

    def extract_meta_reviews(self, soup: BeautifulSoup) -> List[Dict]:
        meta_reviews = []
        meta_section = soup.find('h1', id='metareview-id')
        if not meta_section:
            return meta_reviews

        current = meta_section.find_next_sibling()
        while current:
            if current.name == 'h2' and 'Meta-review #' in current.get_text():
                meta_review = {
                    'meta_reviewer_id': current.get_text().strip(),
                    'recommendation': None,
                    'justification': None
                }
                
                next_ul = current.find_next_sibling('ul')
                if next_ul:
                    for li in next_ul.find_all('li'):
                        strong = li.find('strong')
                        if strong:
                            question = strong.get_text()
                            blockquote = li.find('blockquote')
                            if blockquote:
                                answer = blockquote.get_text().strip()
                                if 'recommendation' in question.lower():
                                    meta_review['recommendation'] = answer
                                elif 'justify' in question.lower():
                                    meta_review['justification'] = answer
                
                meta_reviews.append(meta_review)
            
            current = current.find_next_sibling()
        
        return meta_reviews

    def extract_bibtex(self, soup: BeautifulSoup) -> Optional[str]:
        bibtex_section = soup.find('h1', id='bibtex-id')
        if bibtex_section:
            code_block = bibtex_section.find_next_sibling('pre')
            if code_block:
                return code_block.get_text().strip()
        return None

    def generate_paper_id(self, title: str, authors: List[str]) -> str:
        title_part = re.sub(r'[^\w\s]', '', title or '').replace(' ', '_')
        return f"{title_part}".lower()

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