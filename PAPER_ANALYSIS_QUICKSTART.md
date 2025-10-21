# 论文PDF分析快速开始指南

## 📋 目录
1. [环境安装](#环境安装)
2. [基础使用](#基础使用)
3. [进阶功能](#进阶功能)
4. [实战案例](#实战案例)
5. [常见问题](#常见问题)

---

## 环境安装

### 方式一：标准安装（推荐）

```bash
# 1. 创建conda环境
conda create -n dots_ocr python=3.12
conda activate dots_ocr

# 2. 克隆仓库
git clone https://github.com/rednote-hilab/dots.ocr.git
cd dots.ocr

# 3. 安装PyTorch（根据你的CUDA版本）
# CUDA 12.8
pip install torch==2.7.0 torchvision==0.22.0 --index-url https://download.pytorch.org/whl/cu128

# CUDA 11.8
# pip install torch==2.7.0 torchvision==0.22.0 --index-url https://download.pytorch.org/whl/cu118

# 4. 安装dots.ocr
pip install -e .

# 5. 下载模型权重
python3 tools/download_model.py
```

### 方式二：Docker安装（更简单）

```bash
# 拉取Docker镜像
docker pull rednotehilab/dots.ocr

# 运行容器
docker run -it --gpus all rednotehilab/dots.ocr bash

# 在容器内
cd /workspace
git clone https://github.com/rednote-hilab/dots.ocr.git
cd dots.ocr
pip install -e .
```

---

## 基础使用

### 1. 启动推理服务器

```bash
# 使用vLLM启动服务（推荐，速度快）
vllm serve rednote-hilab/dots.ocr \
    --trust-remote-code \
    --async-scheduling \
    --gpu-memory-utilization 0.95 \
    --port 8000

# 服务器启动成功后会显示：
# INFO: Application startup complete.
# INFO: Uvicorn running on http://0.0.0.0:8000
```

**注意**：
- 需要GPU（建议V100/A100/T4）
- 显存需求：~8GB
- 启动时间：约1-2分钟

### 2. 解析单个论文图片

```bash
# 在新终端中运行
python3 dots_ocr/parser.py demo/demo_image1.jpg

# 输出文件将保存在 ./output/demo_image1/ 目录下：
# - demo_image1.json        # 结构化数据（bbox、类别、文本）
# - demo_image1.md          # Markdown格式文本
# - demo_image1_nohf.md     # 去除页眉页脚的版本
# - demo_image1.jpg         # 标注了版面的可视化图片
```

### 3. 解析完整论文PDF

```bash
# 解析PDF（自动处理多页）
python3 dots_ocr/parser.py paper.pdf --num_thread 64

# 参数说明：
# --num_thread 64  # 并行处理的线程数（根据CPU核心数调整）
# --dpi 200        # PDF渲染DPI（默认200，更高=更清晰但更慢）
# --output ./results  # 输出目录
```

### 4. 解析结果示例

**输出的JSON结构**：
```json
[
  {
    "bbox": [100, 50, 1800, 150],
    "category": "Title",
    "text": "Attention Is All You Need"
  },
  {
    "bbox": [100, 200, 900, 400],
    "category": "Text",
    "text": "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks..."
  },
  {
    "bbox": [100, 450, 900, 600],
    "category": "Formula",
    "text": "$$\\text{Attention}(Q, K, V) = \\text{softmax}\\left(\\frac{QK^T}{\\sqrt{d_k}}\\right)V$$"
  },
  {
    "bbox": [100, 650, 1800, 1200],
    "category": "Table",
    "text": "<table><tr><th>Model</th><th>BLEU</th></tr><tr><td>Base</td><td>27.3</td></tr></table>"
  }
]
```

---

## 进阶功能

### 1. 不同解析模式

#### 模式一：完整版面解析（默认）
```bash
python3 dots_ocr/parser.py paper.pdf --prompt prompt_layout_all_en
```
- 输出：版面检测 + 文本识别 + 结构化
- 适用：需要完整信息的场景

#### 模式二：仅版面检测
```bash
python3 dots_ocr/parser.py paper.pdf --prompt prompt_layout_only_en
```
- 输出：只有bbox和类别，无文本
- 适用：版面分析、数据标注

#### 模式三：纯文字提取
```bash
python3 dots_ocr/parser.py paper.pdf --prompt prompt_ocr
```
- 输出：纯文本（无bbox）
- 适用：全文检索、翻译

#### 模式四：指定区域OCR
```bash
python3 dots_ocr/parser.py paper.jpg \
    --prompt prompt_grounding_ocr \
    --bbox 100 200 500 600
```
- 输出：只识别指定矩形区域的文本
- 适用：提取特定段落、表格

### 2. Python API调用

#### 基础示例
```python
from dots_ocr.parser import DotsOCRParser

# 初始化解析器
parser = DotsOCRParser(
    ip='localhost',
    port=8000,
    dpi=200,
    num_thread=64
)

# 解析PDF
results = parser.parse_file(
    input_path='paper.pdf',
    output_dir='./output',
    prompt_mode='prompt_layout_all_en'
)

# 访问结果
for page in results:
    print(f"Page {page['page_no']}")
    print(f"布局信息: {page['layout_info_path']}")
    print(f"Markdown: {page['md_content_path']}")
```

#### 提取特定元素
```python
import json

# 读取JSON结果
with open('./output/paper/paper_page_0.json', 'r') as f:
    cells = json.load(f)

# 提取所有公式
formulas = [
    cell for cell in cells
    if cell['category'] == 'Formula'
]

print(f"共找到 {len(formulas)} 个公式：")
for i, formula in enumerate(formulas):
    print(f"\n公式 {i+1}:")
    print(formula['text'])

# 提取所有表格
tables = [
    cell for cell in cells
    if cell['category'] == 'Table'
]

# 将HTML表格转DataFrame
import pandas as pd
from io import StringIO

for i, table in enumerate(tables):
    df = pd.read_html(StringIO(table['text']))[0]
    print(f"\n表格 {i+1}:")
    print(df)
    # 导出为Excel
    df.to_excel(f'table_{i+1}.xlsx', index=False)
```

### 3. 批量处理论文

```python
from pathlib import Path
from dots_ocr.parser import DotsOCRParser
import json

parser = DotsOCRParser(num_thread=64)

# 获取所有PDF文件
pdf_dir = Path('./papers')
pdf_files = list(pdf_dir.glob('*.pdf'))

# 批量处理
all_formulas = []
all_tables = []

for pdf_file in pdf_files:
    print(f"处理: {pdf_file.name}")

    results = parser.parse_file(
        input_path=str(pdf_file),
        output_dir='./output'
    )

    # 读取每页的JSON
    for page in results:
        if 'layout_info_path' in page:
            with open(page['layout_info_path'], 'r') as f:
                cells = json.load(f)

            # 收集公式
            formulas = [c for c in cells if c['category'] == 'Formula']
            all_formulas.extend(formulas)

            # 收集表格
            tables = [c for c in cells if c['category'] == 'Table']
            all_tables.extend(tables)

print(f"\n总计: {len(all_formulas)} 个公式, {len(all_tables)} 个表格")

# 导出所有公式到LaTeX文件
with open('all_formulas.tex', 'w') as f:
    for i, formula in enumerate(all_formulas):
        f.write(f"% Formula {i+1}\n")
        f.write(formula['text'] + "\n\n")
```

---

## 实战案例

### 案例1：论文文献综述助手

**需求**：从20篇论文中提取实验结果表格，生成对比分析

```python
from dots_ocr.parser import DotsOCRParser
import pandas as pd
from io import StringIO
import re

parser = DotsOCRParser()

def extract_experiment_tables(pdf_path):
    """提取论文中的实验结果表格"""
    results = parser.parse_file(pdf_path)

    experiment_tables = []

    for page in results:
        if 'layout_info_path' not in page:
            continue

        with open(page['layout_info_path'], 'r') as f:
            cells = json.load(f)

        # 查找表格
        for cell in cells:
            if cell['category'] != 'Table':
                continue

            # 检查表格是否包含实验关键词
            html_text = cell['text'].lower()
            if any(keyword in html_text for keyword in
                   ['accuracy', 'precision', 'recall', 'f1', 'bleu', 'rouge']):
                try:
                    df = pd.read_html(StringIO(cell['text']))[0]
                    experiment_tables.append({
                        'page': page['page_no'],
                        'bbox': cell['bbox'],
                        'data': df
                    })
                except:
                    pass

    return experiment_tables

# 处理多篇论文
papers = ['paper1.pdf', 'paper2.pdf', 'paper3.pdf']
all_results = {}

for paper in papers:
    print(f"处理 {paper}...")
    tables = extract_experiment_tables(paper)
    all_results[paper] = tables
    print(f"  找到 {len(tables)} 个实验表格")

# 生成对比报告
with pd.ExcelWriter('literature_review.xlsx') as writer:
    for paper, tables in all_results.items():
        for i, table in enumerate(tables):
            sheet_name = f"{paper[:10]}_T{i+1}"[:31]  # Excel sheet名称限制
            table['data'].to_excel(writer, sheet_name=sheet_name)
```

### 案例2：公式库构建

**需求**：从论文中提取所有数学公式，构建可搜索的公式库

```python
from dots_ocr.parser import DotsOCRParser
import json
import sqlite3
from pathlib import Path

parser = DotsOCRParser()

# 创建数据库
conn = sqlite3.connect('formula_database.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS formulas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_name TEXT,
    page_number INTEGER,
    bbox TEXT,
    latex_code TEXT,
    context TEXT
)
''')

def extract_formulas_with_context(pdf_path):
    """提取公式及其上下文"""
    results = parser.parse_file(pdf_path)
    paper_name = Path(pdf_path).stem

    for page in results:
        if 'layout_info_path' not in page:
            continue

        with open(page['layout_info_path'], 'r') as f:
            cells = json.load(f)

        # 按阅读顺序排序（已排序）
        for i, cell in enumerate(cells):
            if cell['category'] == 'Formula':
                # 获取上下文（前后的文本元素）
                context_before = ""
                context_after = ""

                if i > 0 and cells[i-1]['category'] == 'Text':
                    context_before = cells[i-1]['text'][-200:]  # 取前面200字

                if i < len(cells)-1 and cells[i+1]['category'] == 'Text':
                    context_after = cells[i+1]['text'][:200]  # 取后面200字

                # 插入数据库
                cursor.execute('''
                INSERT INTO formulas (paper_name, page_number, bbox, latex_code, context)
                VALUES (?, ?, ?, ?, ?)
                ''', (
                    paper_name,
                    page['page_no'],
                    json.dumps(cell['bbox']),
                    cell['text'],
                    context_before + " ... " + context_after
                ))

# 批量处理
for pdf_file in Path('./papers').glob('*.pdf'):
    print(f"处理 {pdf_file.name}...")
    extract_formulas_with_context(str(pdf_file))

conn.commit()

# 搜索示例
def search_formulas(keyword):
    """搜索包含特定关键词的公式"""
    cursor.execute('''
    SELECT paper_name, page_number, latex_code, context
    FROM formulas
    WHERE latex_code LIKE ? OR context LIKE ?
    ''', (f'%{keyword}%', f'%{keyword}%'))

    return cursor.fetchall()

# 搜索包含"attention"的公式
results = search_formulas('attention')
for paper, page, latex, context in results:
    print(f"\n【{paper}】第{page}页:")
    print(f"公式: {latex}")
    print(f"上下文: {context}")
```

### 案例3：多语言论文翻译（保留格式）

```python
from dots_ocr.parser import DotsOCRParser
from openai import OpenAI  # 使用任何翻译API

parser = DotsOCRParser()
translator = OpenAI(api_key='your-key')

def translate_paper_preserving_layout(pdf_path, target_lang='zh'):
    """翻译论文但保留公式和表格"""
    results = parser.parse_file(pdf_path)

    translated_content = []

    for page in results:
        if 'layout_info_path' not in page:
            continue

        with open(page['layout_info_path'], 'r') as f:
            cells = json.load(f)

        for cell in cells:
            category = cell['category']

            # 公式和表格不翻译
            if category in ['Formula', 'Table', 'Picture']:
                translated_content.append(cell['text'])

            # 文本内容翻译
            elif category in ['Text', 'Title', 'Section-header', 'Caption']:
                # 调用翻译API
                response = translator.chat.completions.create(
                    model="gpt-4",
                    messages=[{
                        "role": "user",
                        "content": f"Translate to {target_lang}: {cell['text']}"
                    }]
                )
                translated_text = response.choices[0].message.content
                translated_content.append(translated_text)

            # 页眉页脚保留
            else:
                translated_content.append(cell['text'])

    # 生成翻译后的Markdown
    output = '\n\n'.join(translated_content)

    with open('translated_paper.md', 'w', encoding='utf-8') as f:
        f.write(output)

    return output

# 使用
translate_paper_preserving_layout('english_paper.pdf', target_lang='Chinese')
```

---

## 常见问题

### Q1: 公式识别不准确怎么办？

**A**: 尝试以下方法：
1. 提高DPI：`--dpi 300`
2. 确保图片清晰度足够
3. 如果是扫描件，先用图像增强工具处理

```bash
# 使用更高DPI
python3 dots_ocr/parser.py paper.pdf --dpi 300
```

### Q2: 表格结构识别错误？

**A**: dots.ocr在简单表格上表现很好，复杂表格可能需要后处理：

```python
import pandas as pd
from io import StringIO

# 读取表格HTML
html_table = cell['text']

# 使用pandas解析
df = pd.read_html(StringIO(html_table))[0]

# 手动调整列名
df.columns = ['Model', 'BLEU', 'ROUGE']

# 清洗数据
df = df.dropna()
```

### Q3: 处理大批量论文时内存不足？

**A**: 使用生成器模式，逐个处理：

```python
def process_papers_in_batches(pdf_dir, batch_size=5):
    pdf_files = list(Path(pdf_dir).glob('*.pdf'))

    for i in range(0, len(pdf_files), batch_size):
        batch = pdf_files[i:i+batch_size]

        for pdf_file in batch:
            # 处理
            results = parser.parse_file(str(pdf_file))

            # 立即保存结果，释放内存
            save_results(results)
            del results

        # 每批次后清理
        import gc
        gc.collect()
```

### Q4: 如何提高处理速度？

**A**:
1. 使用vLLM而非HuggingFace（快10倍）
2. 增加线程数：`--num_thread 128`
3. 使用GPU推理
4. 批量处理时调整`max_completion_tokens`

```bash
# 启动vLLM时优化
vllm serve rednote-hilab/dots.ocr \
    --trust-remote-code \
    --async-scheduling \
    --gpu-memory-utilization 0.95 \
    --max-model-len 8192  # 如果论文页面简单，可以减小
```

### Q5: 支持哪些语言？

**A**: 支持100种语言，包括：
- 中文（简体/繁体）
- 英文
- 日文、韩文
- 西班牙语、法语、德语
- 阿拉伯语、俄语
- 藏文、梵文等小语种

测试方法：
```python
# 直接处理多语言论文
results = parser.parse_file('arabic_paper.pdf')
# 自动识别语言并提取
```

### Q6: 如何处理扫描版论文（图片质量差）？

**A**:
1. 启用`fitz_preprocess`
2. 提高DPI到300
3. 预处理图像

```bash
# 启用预处理
python3 dots_ocr/parser.py scanned_paper.pdf \
    --dpi 300 \
    --no_fitz_preprocess false
```

或使用图像增强：
```python
from PIL import Image, ImageEnhance

def enhance_scanned_image(image_path):
    img = Image.open(image_path)

    # 增强对比度
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(2.0)

    # 增强锐度
    enhancer = ImageEnhance.Sharpness(img)
    img = enhancer.enhance(1.5)

    return img
```

---

## 性能基准

### 单页论文处理时间

| 页面类型 | GPU | 处理时间 | 备注 |
|---------|-----|---------|------|
| 纯文本 | V100 | ~2秒 | 最简单 |
| 图文混排 | V100 | ~4秒 | 常见论文 |
| 复杂表格 | V100 | ~6秒 | 大表格较慢 |
| 公式密集 | V100 | ~5秒 | 如数学论文 |

### 批量处理吞吐量

```
配置: V100 GPU + 64线程
论文: 100页的PDF（平均复杂度）

处理时间: ~6分钟
吞吐量: ~16页/分钟
```

---

## 下一步建议

1. **熟悉基础功能**：
   - 先用demo图片测试
   - 理解不同prompt模式的区别
   - 查看输出的JSON结构

2. **尝试实际论文**：
   - 从arXiv下载论文
   - 测试公式和表格识别效果
   - 对比不同DPI设置

3. **集成到工作流**：
   - 编写Python脚本自动化处理
   - 构建论文知识库
   - 开发自己的应用

4. **优化和定制**：
   - 根据特定领域微调模型
   - 集成其他工具（翻译、摘要等）
   - 部署为Web服务

---

**祝你使用愉快！如有问题，请参考官方文档或提Issue。**

📚 官方仓库: https://github.com/rednote-hilab/dots.ocr
🤗 模型下载: https://huggingface.co/rednote-hilab/dots.ocr
🌐 在线Demo: https://dotsocr.xiaohongshu.com
