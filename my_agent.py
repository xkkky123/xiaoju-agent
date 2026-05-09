from flask import Flask, request, jsonify, render_template_string
from openai import OpenAI
import re
import os
import json
import io
import contextlib

app = Flask(__name__)

DEEPSEEK_API_KEY = "sk-821d2c47b2df4d5e8519fa0723424e3d"
client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")

MEMORY_FILE = "memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data.get("preferences"), str):
                data["preferences"] = {
                    "code_style": data["preferences"],
                    "game_style": "可爱",
                    "default_language": "中文"
                }
            return data
    return {
        "preferences": {
            "code_style": "简洁、有注释",
            "game_style": "可爱、色彩鲜艳",
            "default_language": "中文"
        },
        "history": []
    }

def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)

def update_preference(memory, key, value):
    if "preferences" not in memory:
        memory["preferences"] = {}
    memory["preferences"][key] = value
    save_memory(memory)
    return f"✅ 已记住：{key} = {value}"

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <title>🍊 小橘 - 听懂大白话</title>
    <style>
        body {
            background: linear-gradient(135deg, #1a1a2e, #16213e);
            font-family: 'Segoe UI', system-ui;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
        }
        .chat-container {
            width: 800px;
            background: rgba(255,255,255,0.1);
            backdrop-filter: blur(10px);
            border-radius: 32px;
            overflow: hidden;
        }
        .chat-header {
            background: #0f3460;
            padding: 20px;
            text-align: center;
            color: white;
            font-size: 24px;
        }
        .chat-messages {
            height: 400px;
            overflow-y: auto;
            padding: 20px;
            background: rgba(0,0,0,0.3);
        }
        .message {
            margin-bottom: 15px;
        }
        .user-message {
            text-align: right;
        }
        .user-message .bubble {
            background: #00b4d8;
            color: white;
            display: inline-block;
            padding: 10px 16px;
            border-radius: 20px;
        }
        .agent-message .bubble {
            background: #e0e0e0;
            color: #1a1a2e;
            display: inline-block;
            padding: 10px 16px;
            border-radius: 20px;
        }
        .input-area {
            display: flex;
            padding: 20px;
            background: #0f3460;
            gap: 10px;
        }
        .input-area input {
            flex: 1;
            padding: 12px;
            border: none;
            border-radius: 28px;
            outline: none;
        }
        .input-area button {
            padding: 12px 24px;
            border: none;
            border-radius: 28px;
            background: #00b4d8;
            color: white;
            cursor: pointer;
        }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="chat-header">🍊 小橘 | 听懂大白话</div>
        <div class="chat-messages" id="messages">
            <div class="agent-message"><div class="bubble">🍊 我是小橘，直接用大白话跟我说，我立刻帮你做。<br>试试「桌面好乱」「下载文件夹归类」「把照片按日期放好」</div></div>
        </div>
        <div class="input-area">
            <input type="text" id="taskInput" placeholder="说点什么..." onkeypress="if(event.keyCode==13) send()">
            <button onclick="send()">发送</button>
        </div>
    </div>
    <script>
        async function send() {
            const input = document.getElementById('taskInput');
            const task = input.value.trim();
            if (!task) return;
            addMessage('user', task);
            input.value = '';
            const response = await fetch('/run', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({task: task})
            });
            const data = await response.json();
            if (data.output) {
                addMessage('agent', data.output);
            } else if (data.error) {
                addMessage('agent', '❌ ' + data.error);
            } else if (data.code) {
                addMessage('agent', '📝 ' + data.code);
            }
        }
        function addMessage(role, text) {
            const messagesDiv = document.getElementById('messages');
            const msgDiv = document.createElement('div');
            msgDiv.className = role + '-message';
            const bubble = document.createElement('div');
            bubble.className = 'bubble';
            bubble.innerText = text;
            msgDiv.appendChild(bubble);
            messagesDiv.appendChild(msgDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

@app.route('/run', methods=['POST'])
def run():
    data = request.get_json()
    task = data.get('task', '')

    # 记忆指令
    if task.startswith("记住"):
        if "=" not in task:
            return jsonify({'output': '格式：记住 偏好名 = 值'})
        parts = task.split("=", 1)
        key = parts[0].replace("记住", "").strip()
        value = parts[1].strip()
        memory = load_memory()
        msg = update_preference(memory, key, value)
        return jsonify({'output': msg})

    # 游戏生成
    if '游戏' in task or 'html' in task or '接星星' in task or '桌面宠物' in task:
        try:
            memory = load_memory()
            pref = memory.get("preferences", {})
            game_style = pref.get("game_style", "可爱")
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": f"你是HTML游戏专家。游戏风格：{game_style}。只返回完整的HTML代码，不要解释。"},
                    {"role": "user", "content": task}
                ]
            )
            html = response.choices[0].message.content
            match = re.search(r'<!DOCTYPE html>.*?</html>', html, re.DOTALL)
            if match:
                html = match.group(0)
            return jsonify({'html': html})
        except Exception as e:
            return jsonify({'error': str(e)})

    # ========== 任何大白话 → 生成代码 → 清洗 → 直接执行 ==========
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个Python代码生成器。用户会用大白话描述需求，你只返回可执行的Python代码，不要解释，不要markdown，不要输出'python'字样。代码要安全、直接、能独立运行。"},
                {"role": "user", "content": task}
            ]
        )
        code = response.choices[0].message.content

        # 清洗：去掉可能出现的 'python' 或 ```python ```
        code = re.sub(r'^python\s*\n', '', code, flags=re.MULTILINE)
        code = re.sub(r'^```python\s*\n', '', code, flags=re.MULTILINE)
        code = re.sub(r'\n```$', '', code, flags=re.MULTILINE)
        code = code.strip()

        # 直接执行
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            try:
                exec(code, {})
                output = f.getvalue()
                return jsonify({'output': output if output.strip() else "✅ 执行完成"})
            except Exception as e:
                return jsonify({'error': f"执行出错：{str(e)}"})
    except Exception as e:
        return jsonify({'error': f"AI生成失败：{str(e)}"})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)