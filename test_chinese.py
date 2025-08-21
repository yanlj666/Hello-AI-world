#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试中文查询的脚本
"""

import requests
import json

def test_chinese_query():
    """测试中文查询功能"""
    url = "http://127.0.0.1:7001/answer"
    
    # 测试中文查询
    test_queries = [
        "材料",
        "保险",
        "理赔",
        "专利权"
    ]
    
    for query in test_queries:
        print(f"\n测试查询: {query}")
        
        payload = {
            "question": query
        }
        
        try:
            response = requests.post(
                url, 
                json=payload,
                headers={'Content-Type': 'application/json; charset=utf-8'},
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"状态: 成功")
                print(f"回答长度: {len(result.get('answer', ''))}")
                print(f"引用数量: {len(result.get('citations', []))}")
                print(f"延迟: {result.get('latency_ms', 0)}ms")
                print(f"检索延迟: {result.get('retrieval_latency_ms', 0)}ms")
                
                # 显示部分回答内容
                answer = result.get('answer', '')
                if answer:
                    print(f"回答预览: {answer[:100]}...")
                else:
                    print("回答为空")
            else:
                print(f"状态: 失败 ({response.status_code})")
                print(f"错误: {response.text}")
                
        except Exception as e:
            print(f"请求异常: {e}")

def test_stats():
    """测试统计接口"""
    url = "http://127.0.0.1:7001/stats"
    
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            stats = response.json()
            print("\n=== 性能统计 ===")
            for key, value in stats.items():
                print(f"{key}: {value}")
        else:
            print(f"统计接口错误: {response.status_code}")
    except Exception as e:
        print(f"统计接口异常: {e}")

if __name__ == "__main__":
    print("开始测试中文查询功能...")
    test_chinese_query()
    test_stats()
    print("\n测试完成！")