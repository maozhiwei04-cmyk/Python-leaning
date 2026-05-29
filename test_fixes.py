import requests

# 测试举一反三功能
def test_similar():
    print("=== 测试举一反三功能 ===")
    
    # 登录
    login_data = {"username": "admin", "password": "123456"}
    login_response = requests.post("http://127.0.0.1:8000/api/login", json=login_data)
    
    if login_response.ok:
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 测试不同的题目内容作为话题
        test_topics = [
            "编写一个使用类与对象的简单程序",  # 应该匹配 类与对象
            "使用for循环遍历列表",              # 应该匹配 循环语句
            "定义一个函数计算两个数的和",        # 应该匹配 函数
            "判断一个数是正数还是负数",          # 应该匹配 条件语句
            "列表的基本操作",                    # 应该匹配 列表操作
            "Python变量命名规则"                 # 应该匹配 Python基础
        ]
        
        for topic in test_topics:
            print(f"\n测试话题: {topic}")
            try:
                response = requests.get(
                    f"http://127.0.0.1:8000/api/similar?topic={topic}",
                    headers=headers
                )
                print(f"状态码: {response.status_code}")
                if response.ok:
                    data = response.json()
                    questions = data.get('similar_questions', [])
                    print(f"返回题目数量: {len(questions)}")
                    if questions:
                        for q in questions:
                            print(f"  - [{q.get('类型', '未知')}] {q.get('题目', '')[:30]}...")
                            print(f"    答案: {q.get('答案', '')[:20]}")
                else:
                    print(f"失败: {response.text[:100]}")
            except Exception as e:
                print(f"异常: {e}")

if __name__ == "__main__":
    test_similar()
