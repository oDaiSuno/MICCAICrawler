#!/usr/bin/env python3
import httpx
import asyncio
import os
import time
import re
import chardet
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import List, Optional


class MICCAICrawler:
    def __init__(self, base_url: str = "https://miccai2021.org/openaccess/paperlinks/", output_dir: str = "2021/htmls", 
                 max_concurrent: int = 10, delay: float = 0.1):
        self.base_url = base_url
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.max_concurrent = max_concurrent
        self.delay = delay
        
        # httpx客户端配置
        self.client_config = {
            'timeout': httpx.Timeout(30.0),
            'limits': httpx.Limits(max_keepalive_connections=20, max_connections=100),
            'headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
        }

    async def get_paper_links(self, list_page_url: str) -> List[str]:
        """获取论文链接列表 - 适配MICCAI2021格式"""
        try:
            async with httpx.AsyncClient(**self.client_config) as client:
                response = await client.get(list_page_url)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.content, 'lxml')
                paper_links = []
                
                # 适配MICCAI2021的HTML结构
                # 查找所有在 <ul><div class="posts-list-item"><li> 结构中的链接
                post_items = soup.find_all('div', class_='posts-list-item')
                
                for item in post_items:
                    # 在每个posts-list-item中查找链接
                    links = item.find_all('a')
                    for link in links:
                        href = link.get('href')
                        if href and href.endswith('.html'):
                            # 检查链接是否指向论文页面（通常包含Paper字样）
                            if 'Paper' in href or 'paper' in href:
                                full_url = urljoin(self.base_url, href)
                                paper_links.append(full_url)
                                print(f"找到论文: {link.get_text().strip()}")
                
                # 如果上面的方法没找到，尝试更通用的方法
                if not paper_links:
                    print("使用posts-list-item未找到链接，尝试通用方法...")
                    for link in soup.find_all('a'):
                        href = link.get('href')
                        if href and href.endswith('.html'):
                            # 检查是否是论文链接（包含Paper或数字模式）
                            if re.search(r'Paper\d+\.html|papers/\d+-Paper\d+\.html', href):
                                full_url = urljoin(self.base_url, href)
                                paper_links.append(full_url)
                                print(f"找到论文: {link.get_text().strip()}")
                
                print(f"总共找到 {len(paper_links)} 个论文链接")
                return paper_links
                
        except Exception as e:
            print(f"获取论文链接失败: {str(e)}")
            return []

    def extract_paper_id(self, url: str) -> Optional[str]:
        """从URL中提取论文ID - 适配MICCAI2021格式"""
        # 适配2021格式: /2021/papers/001-Paper0829.html
        match = re.search(r'/(\d+-Paper\d+)\.html', url)
        if match:
            return match.group(1)
        
        # 适配其他可能的格式
        match = re.search(r'/(Paper\d+)\.html', url)
        if match:
            return match.group(1)
            
        # 如果都不匹配，尝试从完整路径提取
        parsed = urlparse(url)
        filename = Path(parsed.path).stem
        if filename:
            return filename
            
        return None

    def _decode_content(self, response: httpx.Response) -> str:
        """智能解码响应内容，处理编码问题"""
        try:
            # 方法1: 使用httpx的自动编码检测
            if response.encoding:
                return response.text
            
            # 方法2: 检查HTML中的charset声明
            content_bytes = response.content
            if b'charset=' in content_bytes:
                import re
                charset_match = re.search(rb'charset=([^"\s>]+)', content_bytes)
                if charset_match:
                    charset = charset_match.group(1).decode('ascii', errors='ignore')
                    try:
                        return content_bytes.decode(charset)
                    except (UnicodeDecodeError, LookupError):
                        pass
            
            # 方法3: 使用chardet自动检测编码
            detected = chardet.detect(content_bytes)
            if detected['encoding'] and detected['confidence'] > 0.7:
                try:
                    return content_bytes.decode(detected['encoding'])
                except (UnicodeDecodeError, LookupError):
                    pass
            
            # 方法4: 尝试常见编码
            for encoding in ['utf-8', 'gbk', 'gb2312', 'latin1']:
                try:
                    return content_bytes.decode(encoding)
                except UnicodeDecodeError:
                    continue
            
            # 方法5: 最后使用utf-8并忽略错误
            return content_bytes.decode('utf-8', errors='replace')
            
        except Exception as e:
            print(f"编码检测失败，使用默认UTF-8: {e}")
            return response.content.decode('utf-8', errors='replace')

    def _write_file(self, filepath: Path, content: str) -> None:
        """同步写文件的辅助方法"""
        with open(filepath, 'w', encoding='utf-8', newline='') as f:
            f.write(content)

    async def download_paper_html(self, client: httpx.AsyncClient, semaphore: asyncio.Semaphore, 
                                  paper_url: str) -> bool:
        """下载单个论文HTML页面"""
        paper_id = self.extract_paper_id(paper_url)
        if not paper_id:
            print(f"无法提取论文ID: {paper_url}")
            return False
        
        output_file = self.output_dir / f"{paper_id}.html"
        
        if output_file.exists():
            print(f"跳过已存在文件: {output_file.name}")
            return True
        
        async with semaphore:  # 控制并发数量
            try:
                response = await client.get(paper_url)
                response.raise_for_status()
                
                # 使用智能编码解码
                content = self._decode_content(response)
                
                # 异步写文件
                await asyncio.to_thread(self._write_file, output_file, content)
                
                print(f"下载完成: {paper_id}.html")
                
                # 添加延迟以避免过于频繁的请求
                if self.delay > 0:
                    await asyncio.sleep(self.delay)
                
                return True
                
            except Exception as e:
                print(f"下载失败 {paper_url}: {str(e)}")
                return False

    async def crawl_all_papers(self, list_page_url: str) -> None:
        """爬取所有论文页面"""
        # 首先获取所有论文链接
        paper_links = await self.get_paper_links(list_page_url)
        if not paper_links:
            return
        
        # 创建信号量控制并发数
        semaphore = asyncio.Semaphore(self.max_concurrent)
        
        async with httpx.AsyncClient(**self.client_config) as client:
            # 创建所有下载任务
            tasks = []
            for paper_url in paper_links:
                task = self.download_paper_html(client, semaphore, paper_url)
                tasks.append(task)
            
            print(f"开始并发下载 {len(tasks)} 个文件，最大并发数: {self.max_concurrent}")
            start_time = time.time()
            
            # 并发执行所有任务
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 统计结果
            success_count = sum(1 for result in results if result is True)
            end_time = time.time()
            
            print(f"\n爬取完成: {success_count}/{len(paper_links)} 个文件成功下载")
            print(f"总耗时: {end_time - start_time:.2f} 秒")
            print(f"平均速度: {len(paper_links)/(end_time - start_time):.2f} 文件/秒")

    def _read_urls_file(self, filepath: str) -> List[str]:
        """同步读取URL文件的辅助方法"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            return [line.strip() for line in content.splitlines() if line.strip()]

    async def crawl_from_file(self, urls_file: str) -> None:
        """从文件中读取URL并爬取"""
        try:
            # 异步读取文件
            urls = await asyncio.to_thread(self._read_urls_file, urls_file)
            
            if not urls:
                print("URL文件为空")
                return
            
            # 创建信号量控制并发数
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            async with httpx.AsyncClient(**self.client_config) as client:
                # 创建所有下载任务
                tasks = []
                for url in urls:
                    task = self.download_paper_html(client, semaphore, url)
                    tasks.append(task)
                
                print(f"开始并发下载 {len(tasks)} 个文件，最大并发数: {self.max_concurrent}")
                start_time = time.time()
                
                # 并发执行所有任务
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # 统计结果
                success_count = sum(1 for result in results if result is True)
                end_time = time.time()
                
                print(f"\n爬取完成: {success_count}/{len(urls)} 个文件成功下载")
                print(f"总耗时: {end_time - start_time:.2f} 秒")
                print(f"平均速度: {len(urls)/(end_time - start_time):.2f} 文件/秒")
                
        except Exception as e:
            print(f"读取URL文件失败: {str(e)}")

    async def crawl_with_progress(self, list_page_url: str) -> None:
        """带进度显示的爬取方法"""
        paper_links = await self.get_paper_links(list_page_url)
        if not paper_links:
            return
        
        semaphore = asyncio.Semaphore(self.max_concurrent)
        completed = 0
        total = len(paper_links)
        
        async def download_with_progress(client, url):
            nonlocal completed
            result = await self.download_paper_html(client, semaphore, url)
            completed += 1
            if completed % 10 == 0 or completed == total:
                print(f"进度: {completed}/{total} ({completed/total*100:.1f}%)")
            return result
        
        async with httpx.AsyncClient(**self.client_config) as client:
            start_time = time.time()
            tasks = [download_with_progress(client, url) for url in paper_links]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            success_count = sum(1 for result in results if result is True)
            end_time = time.time()
            
            print(f"\n最终结果: {success_count}/{total} 个文件成功下载")
            print(f"总耗时: {end_time - start_time:.2f} 秒")


async def main():
    # 创建爬虫实例
    # max_concurrent: 控制最大并发数，建议根据网站承受能力调整（5-20）
    # delay: 每次请求间隔，降低对服务器的压力
    crawler = MICCAICrawler(max_concurrent=10, delay=0.1)
    
    # 修改为MICCAI2021的URL
    list_page_url = "https://miccai2021.org/openaccess/paperlinks/index.html"
    
    print(f"开始高并发爬取MICCAI2021: {list_page_url}")
    
    # 使用带进度显示的方法
    await crawler.crawl_with_progress(list_page_url)
    
    # 或者使用普通方法
    # await crawler.crawl_all_papers(list_page_url)
    
    # 从文件爬取示例
    # await crawler.crawl_from_file("urls.txt")


if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())