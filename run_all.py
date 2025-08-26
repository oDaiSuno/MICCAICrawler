#!/usr/bin/env python3
"""
MICCAI论文数据一键下载转换脚本
支持2021-2024年度所有论文的下载和JSON转换
"""
import asyncio
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple


# 年份配置 - 各年度的URL和参数设置
YEAR_CONFIGS = {
    '2021': {
        'base_url': 'https://miccai2021.org/openaccess/paperlinks/',
        'list_url': 'https://miccai2021.org/openaccess/paperlinks/index.html',
        'crawler_module': '2021.crawler',
        'extractor_module': '2021.html2json'
    },
    '2022': {
        'base_url': 'https://conferences.miccai.org/2022/papers/',
        'list_url': 'https://conferences.miccai.org/2022/papers/',
        'crawler_module': '2022.crawler',
        'extractor_module': '2022.html2json'
    },
    '2023': {
        'base_url': 'https://conferences.miccai.org/2023/papers',
        'list_url': 'https://conferences.miccai.org/2023/papers',
        'crawler_module': '2023.crawler',
        'extractor_module': '2023.html2json'
    },
    '2024': {
        'base_url': 'https://papers.miccai.org',
        'list_url': 'https://papers.miccai.org/miccai-2024/',
        'crawler_module': '2024.crawler',
        'extractor_module': '2024.html2json'
    }
}


async def run_year_crawler(year: str, config: Dict) -> Tuple[bool, int]:
    """运行指定年份的爬虫"""
    try:
        print(f"\n{'='*50}")
        print(f"开始爬取 MICCAI {year} 年论文")
        print(f"{'='*50}")
        
        # 动态导入年份对应的爬虫模块
        module_name = config['crawler_module']
        module = __import__(module_name, fromlist=['MICCAICrawler'])
        
        # 创建爬虫实例
        crawler = module.MICCAICrawler(
            base_url=config['base_url'],
            output_dir=f"{year}/htmls",
            max_concurrent=8,  # 降低并发以提高稳定性
            delay=0.15
        )
        
        # 开始爬取
        start_time = time.time()
        await crawler.crawl_with_progress(config['list_url'])
        end_time = time.time()
        
        # 统计结果
        html_dir = Path(f"{year}/htmls")
        html_count = len(list(html_dir.glob('*.html'))) if html_dir.exists() else 0
        
        print(f"✅ {year}年爬取完成，耗时 {end_time - start_time:.2f}秒，获得 {html_count} 个文件")
        return True, html_count
        
    except Exception as e:
        print(f"❌ {year}年爬取失败: {str(e)}")
        return False, 0


def run_year_extractor(year: str, config: Dict) -> Tuple[bool, int]:
    """运行指定年份的HTML转JSON"""
    try:
        print(f"\n开始转换 MICCAI {year} 年论文数据...")
        
        # 动态导入年份对应的提取器模块
        module_name = config['extractor_module']
        module = __import__(module_name, fromlist=['PaperExtractor'])
        
        # 创建提取器实例
        extractor = module.PaperExtractor(
            input_dir=f"{year}/htmls",
            output_dir=f"{year}/articles"
        )
        
        # 开始转换
        start_time = time.time()
        extractor.process_all_files()
        end_time = time.time()
        
        # 统计结果
        json_dir = Path(f"{year}/articles")
        json_count = len(list(json_dir.glob('*.json'))) if json_dir.exists() else 0
        
        print(f"✅ {year}年转换完成，耗时 {end_time - start_time:.2f}秒，生成 {json_count} 个JSON文件")
        return True, json_count
        
    except Exception as e:
        print(f"❌ {year}年转换失败: {str(e)}")
        return False, 0


async def process_year(year: str, config: Dict, crawl_only: bool = False) -> Dict:
    """处理单个年份的完整流程"""
    result = {'year': year, 'crawl_success': False, 'extract_success': False, 
              'html_count': 0, 'json_count': 0}
    
    # 第一步：爬取HTML
    crawl_success, html_count = await run_year_crawler(year, config)
    result['crawl_success'] = crawl_success
    result['html_count'] = html_count
    
    if not crawl_success:
        return result
    
    # 如果只爬取不转换，直接返回
    if crawl_only:
        return result
    
    # 第二步：转换为JSON
    extract_success, json_count = run_year_extractor(year, config)
    result['extract_success'] = extract_success
    result['json_count'] = json_count
    
    return result


async def main():
    """主程序入口"""
    print("🚀 MICCAI论文数据一键下载转换工具")
    print("支持年份: 2021, 2022, 2023, 2024")
    
    # 解析命令行参数
    years_to_process = []
    crawl_only = False
    
    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            if arg == '--crawl-only':
                crawl_only = True
            elif arg in YEAR_CONFIGS:
                years_to_process.append(arg)
            elif arg == 'all':
                years_to_process = list(YEAR_CONFIGS.keys())
    else:
        years_to_process = list(YEAR_CONFIGS.keys())
    
    if not years_to_process:
        print("❌ 未指定有效年份")
        print("用法: python run_all.py [年份|all] [--crawl-only]")
        print("示例: python run_all.py 2021 2022")
        print("示例: python run_all.py all --crawl-only")
        return
    
    print(f"📋 计划处理年份: {', '.join(years_to_process)}")
    if crawl_only:
        print("🔄 模式: 仅爬取HTML (不转换JSON)")
    else:
        print("🔄 模式: 完整流程 (爬取+转换)")
    
    # 开始处理
    total_start_time = time.time()
    all_results = []
    
    for year in years_to_process:
        if year not in YEAR_CONFIGS:
            print(f"⚠️  跳过未知年份: {year}")
            continue
        
        config = YEAR_CONFIGS[year]
        result = await process_year(year, config, crawl_only)
        all_results.append(result)
    
    total_end_time = time.time()
    
    # 输出最终统计
    print(f"\n{'='*60}")
    print("📊 处理结果统计")
    print(f"{'='*60}")
    
    total_html = 0
    total_json = 0
    
    for result in all_results:
        year = result['year']
        crawl_status = "✅" if result['crawl_success'] else "❌"
        extract_status = "✅" if result['extract_success'] else "❌" if not crawl_only else "⏭️"
        
        print(f"{year}年: 爬取{crawl_status} HTML:{result['html_count']} | 转换{extract_status} JSON:{result['json_count']}")
        
        total_html += result['html_count']
        total_json += result['json_count']
    
    print(f"\n📈 总计: HTML文件 {total_html} 个, JSON文件 {total_json} 个")
    print(f"⏱️  总耗时: {total_end_time - total_start_time:.2f} 秒")
    print("✨ 处理完成!")


if __name__ == "__main__":
    # 添加项目根目录到Python路径
    import sys
    from pathlib import Path
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))
    
    # 运行主程序
    asyncio.run(main())
