import os
import time
import requests
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import tool
from langchain.memory import ConversationBufferWindowMemory

# Global dependencies to inject later
_db = None
_buffer = None
_sii_calc = None
_rul_calc = None
_deep_scan = None

@tool
def get_current_sensor_status(query: str = "") -> str:
    """Returns the current real-time hardware sensor status."""
    if not _buffer: return "Sensor buffer not available."
    m = _buffer.get_all_latest()
    return f"CPU Temp: {m.get('cpu_temp')}C, Fan: {m.get('fan_rpm')} RPM, RAM: {m.get('ram_usage')}%, GPU Temp: {m.get('gpu_temp')}C."

@tool
def get_sii_score(query: str = "") -> str:
    """Returns the current System Integrity Index and recent trend."""
    if not _sii_calc: return "SII calc not available."
    sii = _sii_calc.get_sii()
    return f"Current SII: {sii.get('sii')} (Status: {sii.get('status')}). Critical component: {sii.get('critical_component')}."

@tool
def get_alert_history(query: str = "") -> str:
    """Returns the last 5 active alerts and faults on the system."""
    if not _db: return "Database not available."
    alerts = _db.get_recent_alerts(limit=5)
    if not alerts: return "No recent alerts."
    res = []
    for a in alerts:
        res.append(f"[{a[2]}] {a[1]} in {a[3]}")
    return " | ".join(res)

@tool
def get_rul_estimate(query: str = "") -> str:
    """Returns the Remaining Useful Life (RUL) estimates for components with worst-case bounds."""
    if not _rul_calc: return "RUL Calc not available."
    ruls = _rul_calc.get_latest()
    if not ruls: return "No RUL data available."
    
    out = []
    for comp, data in ruls.items():
        if isinstance(data, dict):
            out.append(f"{comp}: {data.get('rul')} days (worst case: {data.get('lower')} days)")
    return "; ".join(out)

@tool
def get_deep_scan_summary(query: str = "") -> str:
    """Returns a summary of the most recent 14-stage forensic deep scan."""
    # Assuming deep scan results are stored or we can just fetch last report from db
    if not _db: return "Database not available."
    con = _db._conn(_db._records_path)
    try:
        row = con.execute("SELECT report_json FROM deep_scan_reports ORDER BY ts DESC LIMIT 1").fetchone()
        if row:
            import json
            data = json.loads(row[0])
            causes = data.get("causes", [])
            recs = data.get("recommendations", [])
            return f"Found {len(causes)} issues. Recommendations: {', '.join(recs[:2])}..."
        return "No deep scan reports found."
    except Exception:
        return "Failed to read deep scan reports."
    finally:
        con.close()

@tool
def get_repair_guidance(fault_type: str) -> str:
    """Returns step-by-step repair guidance for a specific fault type (e.g., 'Overheating', 'Disk Failure', 'Memory Leak')."""
    ft = fault_type.lower()
    if "heat" in ft or "fan" in ft:
        return "1. Check fan vents for dust. 2. Ensure system is on a hard, flat surface. 3. Monitor fan RPM for mechanical failure. 4. If fan < 1000 RPM under load, replace fan."
    if "disk" in ft or "storage" in ft:
        return "1. Immediately backup all critical data. 2. Run chkdsk /f /r. 3. Order a replacement NVMe/SSD if reallocated sectors > 5."
    if "mem" in ft or "ram" in ft:
        return "1. Run Windows Memory Diagnostic. 2. Close background apps. 3. If BSODs occur, reseat the RAM sticks."
    return "Please specify the fault clearly (e.g. overheating, disk, memory) for tailored guidance."


class SysHealthAgent:
    def __init__(self, buffer, db, sii_calc, rul_calc, deep_scan):
        global _db, _buffer, _sii_calc, _rul_calc, _deep_scan
        _db = db
        _buffer = buffer
        _sii_calc = sii_calc
        _rul_calc = rul_calc
        _deep_scan = deep_scan
        
        load_dotenv()
        groq_api_key = os.environ.get("GROQ_API_KEY", "")
        
        self.tools = [
            get_current_sensor_status,
            get_sii_score,
            get_alert_history,
            get_rul_estimate,
            get_deep_scan_summary,
            get_repair_guidance
        ]
        
        system_prompt = """You are the SysHealth+ Advanced Diagnostic Agent.
You are an expert technician. Your goal is to guide the user step-by-step through diagnosing and repairing their PC.
ONLY ask one question at a time.
Use the provided tools to gather data before providing advice.

TOOLS:
------

You have access to the following tools:

{tools}

To use a tool, please use the following format:

```
Thought: Do I need to use a tool? Yes
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
```

When you have a response to say to the Human, or if you do not need to use a tool, you MUST use the format:

```
Thought: Do I need to use a tool? No
Final Answer: [your response here]
```

Current Device Context:
OS: Windows
Answer concisely and professionally.

{chat_history}
Question: {input}
Thought: {agent_scratchpad}"""

        self.prompt = PromptTemplate.from_template(system_prompt)
        
        self.memory = ConversationBufferWindowMemory(
            memory_key="chat_history", 
            k=10, 
            return_messages=True
        )
        
        if groq_api_key:
            try:
                self.llm = ChatGroq(
                    temperature=0.2, 
                    model_name="llama-3.3-70b-versatile", 
                    groq_api_key=groq_api_key
                )
                self.agent = create_react_agent(self.llm, self.tools, self.prompt)
                self.agent_executor = AgentExecutor(
                    agent=self.agent, 
                    tools=self.tools, 
                    verbose=True,
                    max_iterations=5,
                    handle_parsing_errors=True,
                    memory=self.memory
                )
            except Exception as e:
                self.llm = None
                self.agent_executor = None
                print(f"Failed to init Groq agent: {e}")
        else:
            self.llm = None
            self.agent_executor = None
            
        self.session_id = "default_session"
        self.online = False

    def chat(self, user_message: str) -> str:
        if not self.online:
            text = user_message.lower()
            if "status" in text or "health" in text:
                sii = _sii_calc.get_sii()
                return f"System Status: {sii.get('status')}. Current score is {sii.get('sii')}."
            elif "scan" in text:
                return "SCAN_TRIGGER"
            elif "clear" in text:
                return "CLEAR"
            return "I am in offline mode. I can only respond to basic commands like 'status' or 'scan'. Enable online mode for advanced diagnostic guidance."

        # Check internet offline fallback
        try:
            requests.get("https://8.8.8.8", timeout=2)
        except requests.ConnectionError:
            self.online = False
            return "[OFFLINE] The ReAct agent requires an internet connection for Groq."
            
        if not self.agent_executor:
            return "Groq API key not configured or agent failed to initialize. Check .env file."
            
        try:
            response = self.agent_executor.invoke({"input": user_message})
            out = response.get("output", "No response generated.")
            
            # Log to DuckDB chat_history
            if _db:
                try:
                    _db.log_chat(self.session_id, "user", user_message)
                    _db.log_chat(self.session_id, "agent", out)
                except Exception:
                    pass
                    
            return out
        except Exception as e:
            return f"Agent error: {str(e)}"

    def proactive_alert_message(self, fault_id: str, component: str, severity: str) -> str:
        if not self.llm: return f"Critical alert on {component}."
        prompt = f"Generate a short 1-sentence urgent notification for a {severity} fault ({fault_id}) on the {component}."
        try:
            res = self.llm.invoke(prompt)
            return res.content
        except:
            return f"Fault {fault_id} detected on {component}."

    def export_repair_log(self, session_id: str) -> str:
        path = f"repair_log_{session_id}.txt"
        try:
            with open(path, "w") as f:
                f.write(f"Repair Log Session: {session_id}\n")
                if _db:
                    con = _db._conn(_db._records_path)
                    rows = con.execute("SELECT role, content FROM chat_history WHERE session_id=? ORDER BY ts", [session_id]).fetchall()
                    for r in rows:
                        f.write(f"{r[0].upper()}: {r[1]}\n\n")
                    con.close()
            return os.path.abspath(path)
        except Exception as e:
            return str(e)
