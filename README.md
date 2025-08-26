# MICCAI Crawler 🐍

> 整理MICCAI 2021-2024年度所有论文数据的工具。

## 📁 数据示例

1. 文件结构

```
MICCAICrawler/
├── 2021/
│   ├── htmls/        # 原始HTML文件
│   └── articles/     # 转换后的JSON文件
├── 2022/
├── 2023/
└── 2024/
```

2. 数据格式
```json
{
  "paper_id": "2d_histology_meets_3d_topology_cytoarchitectonic_brain_mapping_with_graph_neural_networks",
  "title": "2D Histology Meets 3D Topology: Cytoarchitectonic Brain Mapping with Graph Neural Networks",
  "authors": [
    "Christian Schiffer",
    "Katrin Amunts",
    "Stefan Harmeling",
    "Timo Dickscheid"
  ],
  "abstract": "Cytoarchitecture describes the spatial organization of neuronal cells in the brain, including their arrangement into layers and columns with respect to cell density...",
  "links": {
    "main_paper": null,
    "supplementary": null,
    "springer_link": null,
    "shared_link": "https://rdcu.be/cymau",
    "doi": "https://doi.org/10.1007/978-3-030-87237-3_38"
  },
  "code_repository": "https://jugit.fz-juelich.de/c.schiffer/miccai2021_2d_histology_meets_3d_topology",
  "dataset_links": [],
  "reviews": [
    {
      "reviewer_id": "Review #1",
      "contribution": "In this work, the authors propose to combine 2D histology with 3D topology for cytoarchitectonic brain mapping using graph neural networks.",
      "strengths": "The writing is clear and the figure quality is good. The method is comprehensive and the idea of combining 2D histology with 3D topology is novel.",
      "weaknesses": "The authors compare results with a base model, which is also designed by authors themselves. But they didn’t perform comparison with existing work.",
      "clarity": "Good",
      "reproducibility": "The authors agree to release the code but the dataset is not publicly available.",
      "detailed_comments": "The authors can perform comparison with existing work.",
      "overall_opinion": "Probably accept (7)",
      "recommendation": "The results and the novelity of the paper.",
      "ranking_in_stack": "5",
      "papers_in_stack": "3",
      "confidence": "Somewhat confident"
    }
  ],
  "author_feedback": "We thank the reviewers for investing their time and expertise into the reviews...",
  "meta_reviews": [
    {
      "type": "Primary Meta-Review",
      "recommendation": null,
      "assessment": "Although this work provides a novel idea on combining 2D histology with 3D topology for cytoarchitectonic brain mapping by graph neural network...",
      "rating": null,
      "ranking": "6"
    },
    {
      "type": "Meta-review # 1 (Primary)",
      "recommendation": null,
      "assessment": "All concerns are well addressed. The novel idea of combining 2D histology with 3D topology for cytoarchitectonic brain mapping is appreciated.",
      "rating": "Accept",
      "ranking": "3"
    }
  ],
  "bibtex": null,
  "extraction_timestamp": "2025-08-26T16:30:27.613043"
}
```

## 🚀 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 运行脚本
```bash
# 下载并转换所有年份数据
python run_all.py

# 只下载指定年份
python run_all.py 2023 2024

# 只爬取HTML不转换JSON
python run_all.py --crawl-only
```

## 📋 命令选项

- `python run_all.py` - 处理所有年份(2021-2024)
- `python run_all.py 2021 2022` - 只处理指定年份
- `python run_all.py all` - 明确处理所有年份
- `python run_all.py --crawl-only` - 仅爬取HTML文件
- `python run_all.py 2023 --crawl-only` - 爬取2023年HTML



