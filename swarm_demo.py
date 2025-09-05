from swarm import Agent, Swarm
from swarm.types import Result
from mcp_client import MCPClient
import os

# 用 stdio 启动 MCP Server（使用 tsx 运行 TypeScript）
client = MCPClient([
    "npx", "-y", "tsx",
    r"D:\\Course_task\\Research\\paper\\ICLR_0924\\swarm\\mcp\\servers-main\\src\\filesystem\\index.ts",
    r"D:\\Course_task\\Research\\data"
])

"""
三个 Agent：
- File Operator：读取文件内容
- File Analyzer：分析文本并交接给 Report Generator
- Report Generator：生成报告并可保存至磁盘
"""

# 1) Agents 定义
file_operator = Agent(
    name="File Operator",
    instructions="你擅长在允许目录内读取文本文件，为后续分析提供原始内容。",
)

analyzer_agent = Agent(
    name="File Analyzer",
    instructions="你擅长深入分析文本内容，包括主题识别、关键信息提取、内容结构分析、语言风格评估等。请对传入的文本进行全面的智能分析，并将分析结果传递给报告生成器。",
)

report_agent = Agent(
    name="Report Generator",
    instructions="你将基于分析结果生成简洁清晰的中文报告，并可根据需要保存到磁盘。",
)

# 2) 工具函数实现
def read_text(path: str) -> Result:
    content = client.read_file(path)
    # 记录源文件路径，并把控制权交给分析 Agent
    return Result(value=content, agent=analyzer_agent, context_variables={"source_path": path})

def analyze_content(content: str, context_variables) -> Result:
    # 这个函数会被大模型调用，大模型会基于 File Analyzer 的指令进行深入分析
    # 大模型会分析内容并生成分析结果，然后传递给报告生成器
    src = context_variables.get("source_path", "")
    # 将分析任务交给大模型，大模型会生成分析结果
    return Result(value=f"请对以下文件内容进行深入分析：\n\n{content}\n\n请从以下维度进行分析：\n1. 内容主题和主要信息\n2. 关键要点总结\n3. 内容结构和组织方式\n4. 语言风格和特点\n5. 可能的用途或应用场景", agent=report_agent, context_variables={"source_path": src})

def generate_report(analysis_result: str, context_variables) -> str:
    # 获取源路径
    source_path = context_variables.get("source_path", "")
    
    # 报告生成器基于大模型的分析结果生成最终报告
    # analysis_result 就是大模型在 File Analyzer 阶段生成的分析结果
    report = f"智能文件分析报告\n====================\n\n{analysis_result}"
    
    # 同目录生成 report_<原文件名>.txt
    try:
        base = os.path.basename(source_path) or "report"
        name_no_ext = os.path.splitext(base)[0]
        out_dir = os.path.dirname(source_path) or "."
        out_path = os.path.join(out_dir, f"report_{name_no_ext}.txt")
        client.write_file(out_path, report)
        return f"报告已保存至: {out_path}"
    except Exception as e:
        return f"生成报告但保存失败: {e}\n\n{report}"


def save_report(path: str, content: str):
    return client.write_file(path, content)

# 3) 绑定各自工具函数
file_operator.functions = [read_text]
analyzer_agent.functions = [analyze_content]
report_agent.functions = [generate_report]

# ========== 运行 ==========
if __name__ == "__main__":
    client_swarm = Swarm()
    messages = [{
        "role": "user",
        "content": "读取 D:/Course_task/Research/data/temp.log ，分析内容并输出报告到同目录，保存为txt文件，名称自定，确保生成报告文件"
    }]
    # 从文件操作 Agent 起步，模型将依次调用工具并在函数返回 Result(agent=...) 时交接到下个 Agent
    response = client_swarm.run(agent=file_operator, messages=messages, max_turns=8)
    if response.messages:
        print(response.messages[-1].get("content", ""))
