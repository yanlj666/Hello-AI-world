import json
import re
from typing import Dict, List, Any

def load_clauses_mapping(clauses_file: str) -> Dict[str, str]:
    """加载clauses.current.jsonl文件，建立映射关系"""
    mapping = {}
    
    with open(clauses_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                clause = json.loads(line)
                doc_id = clause['doc_id']
                
                # 提取文档名和章节号部分（去掉哈希值）
                # 格式：生意保商户综合险投保说明-2.1~e8543f3c
                if '~' in doc_id:
                    prefix = doc_id.split('~')[0]  # 生意保商户综合险投保说明-2.1
                    mapping[prefix] = doc_id
    
    return mapping

def extract_citation_prefix(citation: str) -> str:
    """从gold_citations中提取前缀部分用于匹配"""
    # 输入格式：生意保商户综合险投保说明-2.1~财产综合险
    # 输出格式：生意保商户综合险投保说明-2.1
    if '~' in citation:
        return citation.split('~')[0]
    return citation

def update_eval_file(eval_file: str, output_file: str, mapping: Dict[str, str]) -> None:
    """更新eval_generated.jsonl文件中的gold_citations字段"""
    updated_count = 0
    not_found_count = 0
    not_found_citations = []
    
    with open(eval_file, 'r', encoding='utf-8') as f_in, \
         open(output_file, 'w', encoding='utf-8') as f_out:
        
        for line_num, line in enumerate(f_in, 1):
            if line.strip():
                data = json.loads(line)
                
                # 更新gold_citations字段
                if 'gold_citations' in data:
                    new_citations = []
                    for citation in data['gold_citations']:
                        prefix = extract_citation_prefix(citation)
                        
                        if prefix in mapping:
                            new_citations.append(mapping[prefix])
                            updated_count += 1
                        else:
                            # 如果找不到映射，保持原样并记录
                            new_citations.append(citation)
                            not_found_count += 1
                            not_found_citations.append(f"Line {line_num}: {citation}")
                    
                    data['gold_citations'] = new_citations
                
                # 写入更新后的数据
                f_out.write(json.dumps(data, ensure_ascii=False) + '\n')
    
    print(f"更新完成！")
    print(f"成功更新的引用数量: {updated_count}")
    print(f"未找到映射的引用数量: {not_found_count}")
    
    if not_found_citations:
        print("\n未找到映射的引用:")
        for citation in not_found_citations[:10]:  # 只显示前10个
            print(f"  {citation}")
        if len(not_found_citations) > 10:
            print(f"  ... 还有 {len(not_found_citations) - 10} 个")

def verify_update(original_file: str, updated_file: str) -> None:
    """验证更新结果"""
    print("\n=== 验证更新结果 ===")
    
    # 读取原文件和更新后文件
    with open(original_file, 'r', encoding='utf-8') as f:
        original_lines = [json.loads(line) for line in f if line.strip()]
    
    with open(updated_file, 'r', encoding='utf-8') as f:
        updated_lines = [json.loads(line) for line in f if line.strip()]
    
    # 验证行数是否一致
    if len(original_lines) != len(updated_lines):
        print(f"❌ 错误：行数不一致！原文件 {len(original_lines)} 行，更新后 {len(updated_lines)} 行")
        return
    
    print(f"✅ 行数一致：{len(original_lines)} 行")
    
    # 验证字段完整性
    for i, (orig, updated) in enumerate(zip(original_lines, updated_lines)):
        # 检查除gold_citations外的字段是否一致
        for key in orig:
            if key != 'gold_citations':
                if orig[key] != updated[key]:
                    print(f"❌ 错误：第 {i+1} 行字段 {key} 不一致")
                    return
    
    print("✅ 除gold_citations外的所有字段保持一致")
    
    # 显示几个更新示例
    print("\n=== 更新示例 ===")
    for i in range(min(3, len(original_lines))):
        orig_citations = original_lines[i]['gold_citations']
        updated_citations = updated_lines[i]['gold_citations']
        
        print(f"\n第 {i+1} 行:")
        print(f"  原始: {orig_citations}")
        print(f"  更新: {updated_citations}")

def main():
    # 文件路径
    clauses_file = r"d:\TraeCode\ClaimsAgent\claims-agent-starter\data\chunks\clauses.current.jsonl"
    eval_file = r"d:\TraeCode\ClaimsAgent\claims-agent-starter\data\eval\eval_generated.jsonl"
    output_file = r"d:\TraeCode\ClaimsAgent\claims-agent-starter\data\eval\eval_generated_updated.jsonl"
    
    print("开始处理文件...")
    
    # 1. 加载映射关系
    print("1. 加载clauses.current.jsonl映射关系...")
    mapping = load_clauses_mapping(clauses_file)
    print(f"   加载了 {len(mapping)} 个映射关系")
    
    # 显示几个映射示例
    print("   映射示例:")
    for i, (key, value) in enumerate(list(mapping.items())[:3]):
        print(f"     {key} -> {value}")
    
    # 2. 更新eval文件
    print("\n2. 更新eval_generated.jsonl文件...")
    update_eval_file(eval_file, output_file, mapping)
    
    # 3. 验证结果
    print("\n3. 验证更新结果...")
    verify_update(eval_file, output_file)
    
    print(f"\n✅ 处理完成！更新后的文件保存为: {output_file}")
    print("请检查结果，如果满意可以替换原文件。")

if __name__ == "__main__":
    main()