import json
import os
import shutil
import subprocess
import threading
import queue

class MCPClient:
    def __init__(self, cmd=None):
        if cmd is None:
            # 解析 npx 绝对路径，兼容 Windows 的 npx.cmd
            npx_path = shutil.which("npx") or shutil.which("npx.cmd")
            if not npx_path:
                raise FileNotFoundError("未找到 npx，请确保已安装 Node.js 并将其添加到 PATH 中")

            cmd = [
                npx_path, "-y", "tsx",
                r"D:\\Course_task\\Research\\paper\\ICLR_0924\\swarm\\mcp\\servers-main\\src\\filesystem\\index.ts",
                r"D:\\Course_task\\Research\\data",
            ]
        else:
            # 若用户传入了形如 ["npx", "-y", ...] 或 ["node", ...]，解析第一个可执行为绝对路径
            if isinstance(cmd, list) and len(cmd) > 0 and isinstance(cmd[0], str):
                exe = cmd[0]
                if not os.path.isabs(exe):
                    resolved = shutil.which(exe) or shutil.which(exe + ".cmd") or shutil.which(exe + ".exe")
                    if resolved:
                        cmd[0] = resolved
        # 启动 MCP Server 子进程（stdio）
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=os.environ.copy(),
        )

        # 消息队列
        self.responses = queue.Queue()

        # 启动后台线程，监听 stdout
        threading.Thread(target=self._listen_stdout, daemon=True).start()

        self._id = 0

    def _listen_stdout(self):
        for line in self.proc.stdout:
            try:
                msg = json.loads(line.strip())
                self.responses.put(msg)
            except Exception as e:
                print("Parse error:", e, line)

    def _call(self, method, params):
        self._id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._id,
            "method": method,
            "params": params
        }
        # 发请求
        self.proc.stdin.write(json.dumps(request) + "\n")
        self.proc.stdin.flush()
        # 等响应
        response = self.responses.get()
        return response

    def read_file(self, path: str):
        # 调用 MCP 工具 read_text_file 返回文本内容
        resp = self._call("tools/call", {"name": "read_text_file", "arguments": {"path": path}})
        # 兼容 content 数组结构
        items = resp.get("result", {}).get("content", [])
        for it in items:
            if isinstance(it, dict) and it.get("type") == "text":
                return it.get("text", "")
        return ""

    def write_file(self, path: str, content: str):
        resp = self._call("tools/call", {"name": "write_file", "arguments": {"path": path, "content": content}})
        return resp.get("result", {})
