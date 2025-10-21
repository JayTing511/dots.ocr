#!/usr/bin/env python3
"""
论文智能分析工具
功能：
1. 提取论文结构（标题、摘要、章节）
2. 提取所有公式并导出LaTeX
3. 提取所有表格并导出Excel
4. 生成论文摘要报告
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any
import pandas as pd
from io import StringIO

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from dots_ocr.parser import DotsOCRParser


class PaperAnalyzer:
    """论文分析器"""

    def __init__(self, ip='localhost', port=8000):
        """初始化解析器"""
        self.parser = DotsOCRParser(
            ip=ip,
            port=port,
            dpi=200,
            num_thread=64
        )

    def analyze_paper(self, pdf_path: str, output_dir: str = None) -> Dict[str, Any]:
        """
        分析论文并提取所有信息

        Args:
            pdf_path: PDF文件路径
            output_dir: 输出目录

        Returns:
            包含所有分析结果的字典
        """
        print(f"📄 正在分析论文: {pdf_path}")

        # 解析PDF
        results = self.parser.parse_file(
            input_path=pdf_path,
            output_dir=output_dir or './output',
            prompt_mode='prompt_layout_all_en'
        )

        # 收集所有页面的数据
        all_cells = []
        for page in results:
            if 'layout_info_path' in page and Path(page['layout_info_path']).exists():
                with open(page['layout_info_path'], 'r', encoding='utf-8') as f:
                    cells = json.load(f)
                    # 添加页码信息
                    for cell in cells:
                        cell['page_no'] = page['page_no']
                    all_cells.extend(cells)

        # 分析各个部分
        analysis = {
            'title': self._extract_title(all_cells),
            'sections': self._extract_sections(all_cells),
            'formulas': self._extract_formulas(all_cells),
            'tables': self._extract_tables(all_cells),
            'figures': self._extract_figures(all_cells),
            'statistics': self._generate_statistics(all_cells),
            'full_text': self._extract_full_text(all_cells)
        }

        return analysis

    def _extract_title(self, cells: List[Dict]) -> str:
        """提取论文标题"""
        titles = [c for c in cells if c['category'] == 'Title']
        if titles:
            return titles[0]['text']
        return "未识别标题"

    def _extract_sections(self, cells: List[Dict]) -> List[Dict]:
        """提取所有章节标题"""
        sections = []
        for cell in cells:
            if cell['category'] == 'Section-header':
                sections.append({
                    'page': cell['page_no'],
                    'title': cell['text'],
                    'bbox': cell['bbox']
                })
        return sections

    def _extract_formulas(self, cells: List[Dict]) -> List[Dict]:
        """提取所有公式"""
        formulas = []
        for i, cell in enumerate(cells):
            if cell['category'] == 'Formula':
                # 尝试获取上下文
                context_before = ""
                context_after = ""

                if i > 0 and cells[i-1]['category'] in ['Text', 'List-item']:
                    context_before = cells[i-1]['text'][-150:]

                if i < len(cells)-1 and cells[i+1]['category'] in ['Text', 'List-item']:
                    context_after = cells[i+1]['text'][:150]

                formulas.append({
                    'page': cell['page_no'],
                    'latex': cell['text'],
                    'context_before': context_before,
                    'context_after': context_after,
                    'bbox': cell['bbox']
                })
        return formulas

    def _extract_tables(self, cells: List[Dict]) -> List[Dict]:
        """提取所有表格"""
        tables = []
        for i, cell in enumerate(cells):
            if cell['category'] == 'Table':
                # 查找表格标题（通常在表格上方的Caption）
                caption = ""
                if i > 0 and cells[i-1]['category'] == 'Caption':
                    caption = cells[i-1]['text']
                elif i < len(cells)-1 and cells[i+1]['category'] == 'Caption':
                    caption = cells[i+1]['text']

                # 尝试解析HTML表格
                dataframe = None
                try:
                    dataframe = pd.read_html(StringIO(cell['text']))[0]
                except Exception as e:
                    print(f"⚠️  表格解析失败 (Page {cell['page_no']}): {e}")

                tables.append({
                    'page': cell['page_no'],
                    'caption': caption,
                    'html': cell['text'],
                    'dataframe': dataframe,
                    'bbox': cell['bbox']
                })
        return tables

    def _extract_figures(self, cells: List[Dict]) -> List[Dict]:
        """提取所有图片信息"""
        figures = []
        for i, cell in enumerate(cells):
            if cell['category'] == 'Picture':
                # 查找图片标题
                caption = ""
                if i > 0 and cells[i-1]['category'] == 'Caption':
                    caption = cells[i-1]['text']
                elif i < len(cells)-1 and cells[i+1]['category'] == 'Caption':
                    caption = cells[i+1]['text']

                figures.append({
                    'page': cell['page_no'],
                    'caption': caption,
                    'bbox': cell['bbox']
                })
        return figures

    def _extract_full_text(self, cells: List[Dict]) -> str:
        """提取全文（排除页眉页脚）"""
        text_parts = []
        for cell in cells:
            if cell['category'] not in ['Page-header', 'Page-footer', 'Picture']:
                if 'text' in cell:
                    text_parts.append(cell['text'])
        return '\n\n'.join(text_parts)

    def _generate_statistics(self, cells: List[Dict]) -> Dict[str, int]:
        """生成统计信息"""
        stats = {
            'total_elements': len(cells),
            'pages': len(set(c['page_no'] for c in cells)),
        }

        # 统计各类元素数量
        for cell in cells:
            category = cell['category']
            if category not in stats:
                stats[category] = 0
            stats[category] += 1

        return stats

    def export_formulas(self, formulas: List[Dict], output_path: str):
        """导出公式到LaTeX文件"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("% 论文公式汇总\n")
            f.write("% Generated by PaperAnalyzer\n\n")

            for i, formula in enumerate(formulas, 1):
                f.write(f"% 公式 {i} (Page {formula['page']})\n")
                if formula['context_before']:
                    f.write(f"% 上文: {formula['context_before']}\n")
                f.write(formula['latex'] + "\n")
                if formula['context_after']:
                    f.write(f"% 下文: {formula['context_after']}\n")
                f.write("\n")

        print(f"✅ 已导出 {len(formulas)} 个公式到: {output_path}")

    def export_tables(self, tables: List[Dict], output_dir: str):
        """导出表格到Excel文件"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 创建一个Excel文件，每个表格一个sheet
        excel_path = output_dir / 'tables.xlsx'

        with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
            for i, table in enumerate(tables, 1):
                if table['dataframe'] is not None:
                    sheet_name = f"Table_{i}_P{table['page']}"[:31]  # Excel限制
                    table['dataframe'].to_excel(writer, sheet_name=sheet_name, index=False)

                    # 同时保存HTML
                    html_path = output_dir / f"table_{i}_page{table['page']}.html"
                    with open(html_path, 'w', encoding='utf-8') as f:
                        f.write(f"<h3>{table['caption']}</h3>\n")
                        f.write(table['html'])

        print(f"✅ 已导出 {len(tables)} 个表格到: {output_dir}")

    def generate_report(self, analysis: Dict, output_path: str):
        """生成分析报告"""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("# 论文分析报告\n\n")

            # 基本信息
            f.write(f"## 📋 基本信息\n\n")
            f.write(f"**标题**: {analysis['title']}\n\n")

            # 统计信息
            stats = analysis['statistics']
            f.write(f"## 📊 统计信息\n\n")
            f.write(f"- 总页数: {stats['pages']}\n")
            f.write(f"- 总元素数: {stats['total_elements']}\n")
            f.write(f"- 章节数: {len(analysis['sections'])}\n")
            f.write(f"- 公式数: {len(analysis['formulas'])}\n")
            f.write(f"- 表格数: {len(analysis['tables'])}\n")
            f.write(f"- 图片数: {len(analysis['figures'])}\n\n")

            # 详细统计
            f.write("### 版面元素分布\n\n")
            for category, count in sorted(stats.items()):
                if category not in ['total_elements', 'pages']:
                    f.write(f"- {category}: {count}\n")
            f.write("\n")

            # 章节结构
            f.write(f"## 📑 章节结构\n\n")
            for section in analysis['sections']:
                f.write(f"- **[Page {section['page']}]** {section['title']}\n")
            f.write("\n")

            # 公式列表
            f.write(f"## 🔢 公式列表\n\n")
            for i, formula in enumerate(analysis['formulas'][:10], 1):  # 只显示前10个
                f.write(f"### 公式 {i} (Page {formula['page']})\n\n")
                f.write(f"{formula['latex']}\n\n")
            if len(analysis['formulas']) > 10:
                f.write(f"*... 还有 {len(analysis['formulas']) - 10} 个公式*\n\n")

            # 表格列表
            f.write(f"## 📊 表格列表\n\n")
            for i, table in enumerate(analysis['tables'], 1):
                f.write(f"### 表格 {i} (Page {table['page']})\n\n")
                if table['caption']:
                    f.write(f"**标题**: {table['caption']}\n\n")
                if table['dataframe'] is not None:
                    f.write(table['dataframe'].to_markdown() + "\n\n")

            # 图片列表
            f.write(f"## 🖼️ 图片列表\n\n")
            for i, figure in enumerate(analysis['figures'], 1):
                f.write(f"- **图 {i}** (Page {figure['page']}): {figure['caption']}\n")

        print(f"✅ 已生成分析报告: {output_path}")


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='论文智能分析工具')
    parser.add_argument('pdf_path', help='论文PDF路径')
    parser.add_argument('--output', '-o', default='./analysis_output',
                        help='输出目录 (默认: ./analysis_output)')
    parser.add_argument('--ip', default='localhost', help='vLLM服务器IP')
    parser.add_argument('--port', type=int, default=8000, help='vLLM服务器端口')

    args = parser.parse_args()

    # 创建输出目录
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 初始化分析器
    analyzer = PaperAnalyzer(ip=args.ip, port=args.port)

    # 分析论文
    print("\n" + "="*60)
    print("📚 论文智能分析工具")
    print("="*60 + "\n")

    analysis = analyzer.analyze_paper(args.pdf_path, output_dir=str(output_dir))

    # 导出结果
    print("\n" + "-"*60)
    print("📦 导出结果...")
    print("-"*60 + "\n")

    # 导出公式
    if analysis['formulas']:
        formulas_path = output_dir / 'formulas.tex'
        analyzer.export_formulas(analysis['formulas'], str(formulas_path))

    # 导出表格
    if analysis['tables']:
        tables_dir = output_dir / 'tables'
        analyzer.export_tables(analysis['tables'], str(tables_dir))

    # 生成报告
    report_path = output_dir / 'analysis_report.md'
    analyzer.generate_report(analysis, str(report_path))

    # 保存完整分析结果（JSON）
    analysis_json = output_dir / 'analysis_full.json'
    with open(analysis_json, 'w', encoding='utf-8') as f:
        # 移除DataFrame对象（不可序列化）
        analysis_serializable = analysis.copy()
        for table in analysis_serializable['tables']:
            table['dataframe'] = None
        json.dump(analysis_serializable, f, ensure_ascii=False, indent=2)
    print(f"✅ 已保存完整分析结果: {analysis_json}")

    # 保存全文
    fulltext_path = output_dir / 'fulltext.md'
    with open(fulltext_path, 'w', encoding='utf-8') as f:
        f.write(analysis['full_text'])
    print(f"✅ 已保存全文: {fulltext_path}")

    # 打印摘要
    print("\n" + "="*60)
    print("📊 分析摘要")
    print("="*60 + "\n")

    print(f"📌 标题: {analysis['title']}")
    print(f"📄 页数: {analysis['statistics']['pages']}")
    print(f"📚 章节: {len(analysis['sections'])} 个")
    print(f"🔢 公式: {len(analysis['formulas'])} 个")
    print(f"📊 表格: {len(analysis['tables'])} 个")
    print(f"🖼️  图片: {len(analysis['figures'])} 个")

    print(f"\n✨ 所有结果已保存到: {output_dir.absolute()}")
    print("\n" + "="*60 + "\n")


if __name__ == '__main__':
    main()
