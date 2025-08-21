#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
条款清洗工具 - build_index.py

功能：
1. 批量清洗保险条款文档（Word/PDF/MD）
2. 拆分成结构化片段
3. 输出到指定目录
4. 支持断点续跑和幂等执行
"""

import os
import sys
import json
import hashlib
import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime

# 文档处理库
try:
    from docx import Document
except ImportError:
    Document = None

try:
    from pdfminer.high_level import extract_text
except ImportError:
    extract_text = None

try:
    import portalocker
except ImportError:
    portalocker = None

try:
    import yaml
except ImportError:
    yaml = None

from loguru import logger


@dataclass
class ChunkMeta:
    """片段元数据"""
    product: str
    article: Optional[int]
    clause: Optional[int]
    source_file: str
    source_hash: str
    text_hash: str


@dataclass
class DocumentChunk:
    """文档片段"""
    doc_id: str
    text: str
    meta: ChunkMeta

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "text": self.text,
            "meta": asdict(self.meta)
        }


@dataclass
class ManifestEntry:
    """清单条目"""
    source_file: str
    source_hash: str
    status: str  # done/inprogress/failed
    output_path: str
    chunk_count: int
    processed_at: str
    error_msg: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


class DocumentParser:
    """文档解析器"""
    
    @staticmethod
    def parse_docx(file_path: str) -> str:
        """解析Word文档"""
        if Document is None:
            raise ImportError("请安装 python-docx: pip install python-docx")
        
        doc = Document(file_path)
        paragraphs = []
        
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                paragraphs.append(text)
        
        return "\n".join(paragraphs)
    
    @staticmethod
    def parse_pdf(file_path: str) -> str:
        """解析PDF文档"""
        if extract_text is None:
            raise ImportError("请安装 pdfminer.six: pip install pdfminer.six")
        
        return extract_text(file_path)
    
    @staticmethod
    def parse_md(file_path: str) -> str:
        """解析Markdown文档"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    @classmethod
    def parse_document(cls, file_path: str) -> str:
        """根据文件扩展名解析文档"""
        ext = Path(file_path).suffix.lower()
        
        if ext == '.docx':
            return cls.parse_docx(file_path)
        elif ext == '.pdf':
            return cls.parse_pdf(file_path)
        elif ext in ['.md', '.txt']:
            return cls.parse_md(file_path)
        else:
            raise ValueError(f"不支持的文件格式: {ext}")


class TextCleaner:
    """文本清洗器"""
    
    @staticmethod
    def clean_text(text: str) -> str:
        """清洗文本，去除噪音"""
        # 去除页眉页脚模式
        text = re.sub(r'第\s*\d+\s*页.*?共\s*\d+\s*页', '', text)
        text = re.sub(r'页码：\d+', '', text)
        
        # 去除多余空白
        text = re.sub(r'\n\s*\n', '\n', text)
        text = re.sub(r'\s+', ' ', text)
        
        # 去除目录模式
        text = re.sub(r'^目\s*录.*?(?=第)', '', text, flags=re.MULTILINE | re.DOTALL)
        
        return text.strip()
    
    @staticmethod
    def split_by_articles(text: str) -> List[Tuple[int, str]]:
        """按条款分割"""
        # 匹配"第X条"模式
        pattern = r'第([一二三四五六七八九十\d]+)条'
        parts = re.split(pattern, text)
        
        articles = []
        for i in range(1, len(parts), 2):
            if i + 1 < len(parts):
                article_num = TextCleaner._chinese_to_num(parts[i])
                content = parts[i + 1].strip()
                if content:
                    articles.append((article_num, content))
        
        return articles
    
    @staticmethod
    def split_by_clauses(text: str) -> List[Tuple[int, str]]:
        """按款项分割"""
        # 匹配"第X款"或"（X）"模式
        patterns = [
            r'第([一二三四五六七八九十\d]+)款',
            r'（([一二三四五六七八九十\d]+)）',
            r'\(([一二三四五六七八九十\d]+)\)'
        ]
        
        clauses = []
        for pattern in patterns:
            parts = re.split(pattern, text)
            if len(parts) > 1:
                for i in range(1, len(parts), 2):
                    if i + 1 < len(parts):
                        clause_num = TextCleaner._chinese_to_num(parts[i])
                        content = parts[i + 1].strip()
                        if content:
                            clauses.append((clause_num, content))
                break
        
        # 如果没有找到款项，返回整段
        if not clauses:
            clauses.append((1, text))
        
        return clauses
    
    @staticmethod
    def split_long_text(text: str, max_length: int = 300) -> List[str]:
        """分割过长文本"""
        if len(text) <= max_length:
            return [text]
        
        # 按句号、分号、换行分割
        sentences = re.split(r'[。；\n]', text)
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            if len(current_chunk + sentence) <= max_length:
                current_chunk += sentence + "。"
            else:
                if current_chunk:
                    chunks.append(current_chunk.rstrip("。"))
                current_chunk = sentence + "。"
        
        if current_chunk:
            chunks.append(current_chunk.rstrip("。"))
        
        return chunks
    
    @staticmethod
    def _chinese_to_num(chinese_num: str) -> int:
        """中文数字转阿拉伯数字"""
        if chinese_num.isdigit():
            return int(chinese_num)
        
        chinese_map = {
            '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
            '六': 6, '七': 7, '八': 8, '九': 9, '十': 10
        }
        
        if chinese_num in chinese_map:
            return chinese_map[chinese_num]
        
        # 处理"十一"、"二十"等
        if '十' in chinese_num:
            if chinese_num.startswith('十'):
                if len(chinese_num) == 1:
                    return 10
                else:
                    return 10 + chinese_map.get(chinese_num[1], 0)
            else:
                parts = chinese_num.split('十')
                tens = chinese_map.get(parts[0], 0) * 10
                ones = chinese_map.get(parts[1], 0) if len(parts) > 1 and parts[1] else 0
                return tens + ones
        
        return 1  # 默认返回1


class IndexBuilder:
    """索引构建器"""
    
    def __init__(self, input_dir: str, output_dir: str, manifest_path: str = None, 
                 product_map: Dict[str, str] = None, resume: bool = False):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.manifest_path = Path(manifest_path) if manifest_path else self.output_dir / "manifest.jsonl"
        self.product_map = product_map or {}
        self.resume = resume
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "partitions").mkdir(exist_ok=True)
        
        # 加载现有清单
        self.manifest = self._load_manifest()
        
        # 文件锁
        self.lock_file = self.output_dir / ".build_index.lock"
    
    def _load_manifest(self) -> Dict[str, ManifestEntry]:
        """加载清单文件"""
        manifest = {}
        if self.manifest_path.exists():
            with open(self.manifest_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        data = json.loads(line)
                        entry = ManifestEntry(**data)
                        manifest[entry.source_file] = entry
        return manifest
    
    def _save_manifest(self):
        """保存清单文件"""
        with open(self.manifest_path, 'w', encoding='utf-8') as f:
            for entry in self.manifest.values():
                f.write(json.dumps(entry.to_dict(), ensure_ascii=False) + '\n')
    
    def _get_file_hash(self, file_path: Path) -> str:
        """计算文件哈希"""
        hasher = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    
    def _get_text_hash(self, text: str) -> str:
        """计算文本哈希"""
        return hashlib.sha1(text.encode('utf-8')).hexdigest()[:8]
    
    def _extract_product_id(self, filename: str) -> str:
        """提取产品ID"""
        # 先检查映射表
        for prefix, product_id in self.product_map.items():
            if filename.lower().startswith(prefix.lower()):
                return product_id
        
        # 默认取文件名前缀
        base_name = Path(filename).stem
        # 提取中文或英文前缀
        match = re.match(r'([\u4e00-\u9fa5a-zA-Z]+)', base_name)
        if match:
            return match.group(1).upper()
        
        return "UNKNOWN"
    
    def _process_document(self, file_path: Path) -> List[DocumentChunk]:
        """处理单个文档"""
        logger.info(f"处理文档: {file_path.name}")
        
        # 解析文档
        try:
            raw_text = DocumentParser.parse_document(str(file_path))
        except Exception as e:
            logger.error(f"解析文档失败 {file_path.name}: {e}")
            raise
        
        # 清洗文本
        cleaned_text = TextCleaner.clean_text(raw_text)
        
        # 提取产品ID
        product_id = self._extract_product_id(file_path.name)
        
        # 计算文件哈希
        source_hash = self._get_file_hash(file_path)
        
        chunks = []
        
        # 按条款分割
        articles = TextCleaner.split_by_articles(cleaned_text)
        
        if not articles:
            # 如果没有找到条款，整个文档作为一个片段
            articles = [(1, cleaned_text)]
        
        for article_num, article_text in articles:
            # 按款项分割
            clauses = TextCleaner.split_by_clauses(article_text)
            
            for clause_num, clause_text in clauses:
                # 分割过长文本
                text_parts = TextCleaner.split_long_text(clause_text)
                
                for i, text_part in enumerate(text_parts):
                    if not text_part.strip():
                        continue
                    
                    text_hash = self._get_text_hash(text_part)
                    
                    # 生成doc_id
                    if len(text_parts) > 1:
                        doc_id = f"{product_id}-{article_num}.{clause_num}.{i+1}~{text_hash}"
                    else:
                        doc_id = f"{product_id}-{article_num}.{clause_num}~{text_hash}"
                    
                    # 创建元数据
                    meta = ChunkMeta(
                        product=product_id,
                        article=article_num,
                        clause=clause_num,
                        source_file=file_path.name,
                        source_hash=source_hash,
                        text_hash=text_hash
                    )
                    
                    # 创建片段
                    chunk = DocumentChunk(
                        doc_id=doc_id,
                        text=text_part.strip(),
                        meta=meta
                    )
                    
                    chunks.append(chunk)
        
        logger.info(f"文档 {file_path.name} 生成 {len(chunks)} 个片段")
        return chunks
    
    def _should_process_file(self, file_path: Path) -> bool:
        """判断是否需要处理文件"""
        if not self.resume:
            return True
        
        filename = file_path.name
        if filename not in self.manifest:
            return True
        
        entry = self.manifest[filename]
        if entry.status == 'failed':
            return True
        
        # 检查文件是否有变化
        current_hash = self._get_file_hash(file_path)
        if entry.source_hash != current_hash:
            logger.info(f"文件 {filename} 已变化，重新处理")
            return True
        
        if entry.status == 'done':
            logger.info(f"文件 {filename} 已处理，跳过")
            return False
        
        return True
    
    def _write_chunks_to_partition(self, chunks: List[DocumentChunk], file_path: Path) -> str:
        """写入分区文件"""
        source_hash = self._get_file_hash(file_path)
        partition_file = self.output_dir / "partitions" / f"{source_hash}.jsonl"
        temp_file = partition_file.with_suffix(".inprogress")
        
        # 原子写入
        with open(temp_file, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + '\n')
        
        # 重命名为最终文件
        temp_file.rename(partition_file)
        
        return str(partition_file)
    
    def build_index(self):
        """构建索引"""
        # 获取文件锁
        if portalocker:
            try:
                lock_fd = open(self.lock_file, 'w')
                portalocker.lock(lock_fd, portalocker.LOCK_EX | portalocker.LOCK_NB)
                logger.info("获取文件锁成功")
            except portalocker.LockException:
                logger.error("另一个进程正在运行，退出")
                return
        
        try:
            # 扫描输入目录
            supported_exts = {'.docx', '.pdf', '.md', '.txt'}
            files_to_process = []
            
            for file_path in self.input_dir.rglob('*'):
                if file_path.is_file() and file_path.suffix.lower() in supported_exts:
                    if self._should_process_file(file_path):
                        files_to_process.append(file_path)
            
            logger.info(f"找到 {len(files_to_process)} 个文件需要处理")
            
            # 处理文件
            for file_path in files_to_process:
                try:
                    # 更新清单状态为进行中
                    self.manifest[file_path.name] = ManifestEntry(
                        source_file=file_path.name,
                        source_hash=self._get_file_hash(file_path),
                        status='inprogress',
                        output_path='',
                        chunk_count=0,
                        processed_at=datetime.now().isoformat()
                    )
                    self._save_manifest()
                    
                    # 处理文档
                    chunks = self._process_document(file_path)
                    
                    # 写入分区文件
                    output_path = self._write_chunks_to_partition(chunks, file_path)
                    
                    # 更新清单状态为完成
                    self.manifest[file_path.name] = ManifestEntry(
                        source_file=file_path.name,
                        source_hash=self._get_file_hash(file_path),
                        status='done',
                        output_path=output_path,
                        chunk_count=len(chunks),
                        processed_at=datetime.now().isoformat()
                    )
                    
                except Exception as e:
                    logger.error(f"处理文件 {file_path.name} 失败: {e}")
                    # 更新清单状态为失败
                    self.manifest[file_path.name] = ManifestEntry(
                        source_file=file_path.name,
                        source_hash=self._get_file_hash(file_path),
                        status='failed',
                        output_path='',
                        chunk_count=0,
                        processed_at=datetime.now().isoformat(),
                        error_msg=str(e)
                    )
                
                # 保存清单
                self._save_manifest()
            
            # 生成聚合文件
            self._generate_aggregated_files()
            
            logger.info("索引构建完成")
            
        finally:
            # 释放文件锁
            if portalocker and 'lock_fd' in locals():
                portalocker.unlock(lock_fd)
                lock_fd.close()
                if self.lock_file.exists():
                    self.lock_file.unlink()
    
    def _generate_aggregated_files(self):
        """生成聚合文件"""
        logger.info("生成聚合文件")
        
        # 生成索引文件
        index_file = self.output_dir / "clauses.index.jsonl"
        current_file = self.output_dir / "clauses.current.jsonl"
        
        with open(index_file, 'w', encoding='utf-8') as idx_f, \
             open(current_file, 'w', encoding='utf-8') as cur_f:
            
            for entry in self.manifest.values():
                if entry.status == 'done' and entry.output_path:
                    # 写入索引
                    idx_f.write(json.dumps({
                        "partition_file": entry.output_path,
                        "source_file": entry.source_file,
                        "chunk_count": entry.chunk_count
                    }, ensure_ascii=False) + '\n')
                    
                    # 读取分区文件并写入聚合文件
                    partition_path = Path(entry.output_path)
                    if partition_path.exists():
                        with open(partition_path, 'r', encoding='utf-8') as part_f:
                            for line in part_f:
                                cur_f.write(line)
        
        logger.info(f"聚合文件生成完成: {index_file}, {current_file}")


def load_product_map(yaml_path: str) -> Dict[str, str]:
    """加载产品映射配置"""
    if not yaml or not Path(yaml_path).exists():
        return {}
    
    with open(yaml_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
        return config.get('product_map', {})


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='条款清洗工具')
    parser.add_argument('--input', required=True, help='输入目录')
    parser.add_argument('--out', required=True, help='输出目录')
    parser.add_argument('--manifest', help='清单文件路径')
    parser.add_argument('--resume', action='store_true', help='启用断点续跑')
    parser.add_argument('--product-map', help='产品映射YAML文件')
    parser.add_argument('--log-level', default='INFO', help='日志级别')
    
    args = parser.parse_args()
    
    # 配置日志
    logger.remove()
    logger.add(sys.stderr, level=args.log_level)
    
    # 检查依赖
    missing_deps = []
    if Document is None:
        missing_deps.append('python-docx')
    if extract_text is None:
        missing_deps.append('pdfminer.six')
    if portalocker is None:
        missing_deps.append('portalocker')
    if yaml is None and args.product_map:
        missing_deps.append('pyyaml')
    
    if missing_deps:
        logger.error(f"缺少依赖包: {', '.join(missing_deps)}")
        logger.error(f"请运行: pip install {' '.join(missing_deps)}")
        sys.exit(1)
    
    # 加载产品映射
    product_map = {}
    if args.product_map:
        product_map = load_product_map(args.product_map)
        logger.info(f"加载产品映射: {len(product_map)} 项")
    
    # 构建索引
    builder = IndexBuilder(
        input_dir=args.input,
        output_dir=args.out,
        manifest_path=args.manifest,
        product_map=product_map,
        resume=args.resume
    )
    
    builder.build_index()


if __name__ == '__main__':
    main()
