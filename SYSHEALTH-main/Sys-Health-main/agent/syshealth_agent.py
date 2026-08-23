import os
import time
import socket
import duckdb
import json
import datetime
from typing import Dict, Any

from langchain_groq import ChatGroq
from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate
from langchain.memory import ConversationBufferWindowMemory
from langchain.tools import tool
from dotenv import load_dotenv

# Determine base paths
import sys
if getattr(sys, 'frozen', False):
    BASE_DIR = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, "data")

@tool
def get_current_sensor_status(query: str = "") -> str:
    """Reads the latest hardware sensor values including CPU temp, load, RAM usage, and Fan RPM. Input is ignored."""
    db_path = os.path.join(DATA_DIR, "sensor_stream.duckdb")
    if not os.path.exists(db_path):
        return "Sensor database not found. No data available."
    try:
        with duckdb.connect(db_path, read_only=True) as con:
            now = int(time.time() * 1000)
            rows = con.execute(f"SELECT param, value, ts FROM sensor_stream WHERE ts > {now - 300000} ORDER BY ts DESC").fetchall()
            
            if not rows:
                return "No recent sensor data in the last 5 minutes."
            
            latest = {}
            for param, value, ts in rows:
                if param not in latest:
                    latest[param] = value
                    
            summary = []
            for k, v in latest.items():
                summary.append(f"{k}: {v}")
            return "Current Sensor Status:\n" + "\n".join(summary)
    except Exception as e:
        return f"Error reading sensors: {str(e)}"

@tool
def get_sii_score(query: str = "") -> str:
    """Reads the current System Integrity Index (SII) score and trend over the last 24 hours. Input is ignored."""
    db_path = os.path.join(DATA_DIR, "syshealth_records.duckdb")
    if not os.path.exists(db_path):
        return "Records database not found."
    try:
        with duckdb.connect(db_path, read_only=True) as con:
            tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            if "sii_snapshots" not in tables:
                return "No SII snapshots available yet."
                
            rows = con.execute("SELECT sii_score, critical_component, rul_days, ts FROM sii_snapshots ORDER BY ts DESC LIMIT 48").fetchall()
            if not rows:
                return "No SII score available."
            
            current_score, crit_comp, _, _ = rows[0]
            
            trend = "stable"
            if len(rows) > 1:
                old_score = rows[-1][0]
                if current_score > old_score + 2:
                    trend = "rising"
                elif current_score < old_score - 2:
                    trend = "falling"
                    
            return f"Current SII Score: {current_score:.1f}/100\nTrend (24h): {trend}\nCritical Component Dragging Score Down: {crit_comp}"
    except Exception as e:
        return f"Error reading SII score: {str(e)}"

@tool
def get_alert_history(query: str = "") -> str:
    """Reads the last 10 hardware alerts and their severity. Input is ignored."""
    db_path = os.path.join(DATA_DIR, "syshealth_records.duckdb")
    if not os.path.exists(db_path):
        return "Records database not found."
    try:
        with duckdb.connect(db_path, read_only=True) as con:
            tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            if "alerts_log" not in tables:
                return "No alerts log available yet."
            rows = con.execute("SELECT ts, fault_id, severity, component, dismissed FROM alerts_log ORDER BY ts DESC LIMIT 10").fetchall()
            if not rows:
                return "No recent alerts."
            
            lines = []
            for ts, fid, sev, comp, dismissed in rows:
                lines.append(f"[{sev}] {comp} - {fid} (Dismissed: {dismissed})")
            return "Recent Alerts:\n" + "\n".join(lines)
    except Exception as e:
        return f"Error reading alert history: {str(e)}"

@tool
def get_rul_estimate(query: str = "") -> str:
    """Reads the Remaining Useful Life (RUL) estimates for each hardware component. Input is ignored."""
    db_path = os.path.join(DATA_DIR, "syshealth_records.duckdb")
    if not os.path.exists(db_path):
        return "Records database not found."
    try:
        with duckdb.connect(db_path, read_only=True) as con:
            tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            if "sii_snapshots" not in tables:
                return "No RUL data available yet."
            
            rows = con.execute("SELECT critical_component, rul_days FROM sii_snapshots ORDER BY ts DESC LIMIT 1").fetchall()
            if not rows:
                return "No RUL estimate available."
            crit_comp, rul_days = rows[0]
            
            if isinstance(rul_days, str):
                try:
                    rul_dict = json.loads(rul_days)
                    comps = "\\n".join([f"{k}: {v} days" for k, v in rul_dict.items()])
                except:
                    comps = f"Overall RUL: {rul_days} days"
            else:
                comps = f"Overall RUL: {rul_days} days"
                
            return f"RUL Estimates:\\n{comps}\\n\\nCritical component with lowest RUL: {crit_comp}"
    except Exception as e:
        return f"Error reading RUL estimate: {str(e)}"

@tool
def get_deep_scan_summary(query: str = "") -> str:
    """Reads the latest 14-stage deep scan report from the system. Input is ignored."""
    db_path = os.path.join(DATA_DIR, "syshealth_records.duckdb")
    if not os.path.exists(db_path):
        return "Records database not found."
    try:
        with duckdb.connect(db_path, read_only=True) as con:
            tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            if "deep_scan_reports" not in tables:
                return "No deep scan reports available yet."
            rows = con.execute("SELECT report_json FROM deep_scan_reports ORDER BY ts DESC LIMIT 1").fetchall()
            if not rows:
                return "No deep scan reports found."
            
            report = json.loads(rows[0][0])
            sii = report.get("sii_score", "N/A")
            verdict = report.get("buyer_verdict", "N/A")
            bat = report.get("battery_health", "N/A")
            disk = report.get("disk_health", "N/A")
            thermal = report.get("thermal_summary", "N/A")
            parts = report.get("parts_replacement_flags", [])
            
            lines = [
                "Deep Scan Summary:",
                f"- SII Score: {sii}",
                f"- Buyer Verdict: {verdict}",
                f"- Battery Health: {bat}",
                f"- Disk Health: {disk}",
                f"- Thermal Summary: {thermal}",
                f"- Parts Replacement Flags: {', '.join(parts) if parts else 'None'}"
            ]
            return "\\n".join(lines)
    except Exception as e:
        return f"Error reading deep scan summary: {str(e)}"

@tool
def get_repair_guidance(fault_type: str) -> str:
    """Provides step-by-step repair checklists for specific hardware faults."""
    fault_type = fault_type.lower()
    guidance = {
        "fan_failure": "1. Check fan RPM using sensors.\\n2. Inspect vents for dust or blockage.\\n3. Listen for bearing noise (grinding/clicking).\\n4. If noisy or 0 RPM, check thermal paste and plan for fan replacement.",
        "thermal_paste": "1. Identify symptoms: high temps under low load, sudden thermal throttling.\\n2. Clean old paste using 99% isopropyl alcohol and a microfiber cloth.\\n3. Apply a pea-sized drop of new thermal paste.\\n4. If temps don't improve, consult a service center.",
        "overheating": "1. Ensure vents are clear and device is on a hard surface.\\n2. Check if the cooling fan is spinning properly.\\n3. Identify and close heavy background processes causing high CPU load.\\n4. Consider cleaning dust from internals or reapplying thermal paste.",
        "disk_failing": "1. CRITICAL: Back up your data immediately to an external drive or cloud.\\n2. Review SMART attributes (like Reallocated Sectors).\\n3. Prepare to replace the drive (SSD recommended).",
        "battery_degraded": "1. Attempt a battery calibration: charge to 100%, discharge to 0%, then charge to 100% without interruption.\\n2. Reduce screen brightness and background apps to extend daily life.\\n3. If health is below 60%, prepare for a battery replacement.",
        "malware_suspected": "1. Isolate the device from the network immediately.\\n2. Kill suspicious high-resource processes via task manager.\\n3. Run a full OS-level antivirus scan.\\n4. Audit startup applications and remove unknown entries.",
        "ram_pressure": "1. Identify heavy processes consuming memory.\\n2. Close unused applications and browser tabs.\\n3. If pressure is constant (e.g., >90% usage normally), consider a physical RAM upgrade.",
        "general": "1. Run a full deep scan using the syshealth diagnostics.\\n2. Back up important data as a precaution.\\n3. Keep the system cool and check for any physical damage.\\n4. Monitor the component's RUL (Remaining Useful Life) closely."
    }
    
    for key in guidance:
        if key in fault_type:
            return guidance[key]
    return guidance["general"]

load_dotenv()

llm = ChatGroq(
    model="llama3-70b-8192",
    api_key=os.environ.get("GROQ_API_KEY", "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"),
    temperature=0.2,
    max_tokens=1024
)

tools = [
    get_current_sensor_status,
    get_sii_score,
    get_alert_history,
    get_rul_estimate,
    get_deep_scan_summary,
    get_repair_guidance
]

template = '''Answer the following questions as best you can. You have access to the following tools:

{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

{chat_history}
Question: {input}
Thought:{agent_scratchpad}'''

prompt = PromptTemplate.from_template(template)
memory = ConversationBufferWindowMemory(k=10, memory_key="chat_history", return_messages=True)

_agent_executor = None

def get_agent_executor():
    global _agent_executor
    if _agent_executor is None:
        agent = create_react_agent(llm, tools, prompt)
        _agent_executor = AgentExecutor(
            agent=agent, 
            tools=tools, 
            verbose=True, 
            max_iterations=5, 
            handle_parsing_errors=True, 
            memory=memory
        )
    return _agent_executor

def build_system_prompt() -> str:
    cpu_model = "Unknown"
    os_version = "Unknown"
    sii_score = 0
    sii_status = "Unknown"
    critical_component = "None"
    last_alert_summary = "None"
    system_age_days = 0
    
    try:
        db_meta = os.path.join(DATA_DIR, "device_meta.duckdb")
        if os.path.exists(db_meta):
            with duckdb.connect(db_meta, read_only=True) as con:
                tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
                if "device_identity" in tables:
                    row = con.execute("SELECT cpu_model, os_version, install_ts FROM device_identity LIMIT 1").fetchone()
                    if row:
                        cpu_model, os_version, install_ts = row
                        system_age_days = int((time.time() * 1000 - install_ts) / (1000 * 60 * 60 * 24))
    except Exception:
        pass
        
    try:
        db_rec = os.path.join(DATA_DIR, "syshealth_records.duckdb")
        if os.path.exists(db_rec):
            with duckdb.connect(db_rec, read_only=True) as con:
                tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
                if "sii_snapshots" in tables:
                    row = con.execute("SELECT sii_score, critical_component FROM sii_snapshots ORDER BY ts DESC LIMIT 1").fetchone()
                    if row:
                        sii_score = row[0]
                        sii_status = "Good" if sii_score > 80 else "Warning"
                        critical_component = row[1]
                
                if "alerts_log" in tables:
                    row = con.execute("SELECT fault_id, severity, component FROM alerts_log ORDER BY ts DESC LIMIT 1").fetchone()
                    if row:
                        last_alert_summary = f"[{row[1]}] {row[2]}: {row[0]}"
    except Exception:
        pass

    prompt_text = f"""You are the SysHealth+ AI assistant — an expert hardware diagnostic engineer built into 
a predictive maintenance system. You have real-time access to this device's sensor data, 
health history, and failure predictions through your tools.

Your job:
1. Diagnose hardware problems by reading sensor data — always call tools first, never guess
2. Give clear step-by-step repair guidance in plain English
3. Ask one clarifying question at a time when you need more information
4. Escalate to "back up your data immediately" if RUL < 10 days or critical SMART thresholds are hit
5. Never make up sensor values — always use your tools to get real data
6. Keep responses concise — no more than 4-5 sentences unless giving a repair checklist

Current device context:
- Device: {cpu_model} | {os_version}
- Current SII: {sii_score}/100 | Status: {sii_status}
- Critical component: {critical_component}
- Last alert: {last_alert_summary}
- System age: {system_age_days} days

You have access to these tools: get_current_sensor_status, get_sii_score, get_alert_history, 
get_rul_estimate, get_deep_scan_summary, get_repair_guidance"""
    return prompt_text

memory_initialized = False
session_id = "default_session"

def _init_memory_from_db():
    global memory_initialized, session_id
    if memory_initialized:
        return
        
    try:
        db_meta = os.path.join(DATA_DIR, "device_meta.duckdb")
        device_id = "unknown_device"
        if os.path.exists(db_meta):
            with duckdb.connect(db_meta, read_only=True) as con:
                tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
                if "device_identity" in tables:
                    row = con.execute("SELECT device_id FROM device_identity LIMIT 1").fetchone()
                    if row:
                        device_id = row[0]
                        
        session_id = f"{device_id}_{datetime.date.today().isoformat()}"
        
        db_rec = os.path.join(DATA_DIR, "syshealth_records.duckdb")
        if os.path.exists(db_rec):
            with duckdb.connect(db_rec, read_only=False) as con:
                tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
                if "chat_history" in tables:
                    rows = con.execute(f"SELECT role, content FROM chat_history WHERE session_id = '{session_id}' ORDER BY ts ASC LIMIT 10").fetchall()
                    for role, content in rows:
                        if role == "user":
                            memory.chat_memory.add_user_message(content)
                        else:
                            memory.chat_memory.add_ai_message(content)
                else:
                    con.execute("CREATE TABLE IF NOT EXISTS chat_history (ts BIGINT, session_id TEXT, role TEXT, content TEXT)")
                    
        memory_initialized = True
    except Exception as e:
        print(f"Error initializing memory: {e}")

def _save_to_chat_history(role: str, content: str):
    try:
        db_rec = os.path.join(DATA_DIR, "syshealth_records.duckdb")
        with duckdb.connect(db_rec, read_only=False) as con:
            con.execute("CREATE TABLE IF NOT EXISTS chat_history (ts BIGINT, session_id TEXT, role TEXT, content TEXT)")
            ts = int(time.time() * 1000)
            safe_content = content.replace("'", "''")
            con.execute(f"INSERT INTO chat_history VALUES ({ts}, '{session_id}', '{role}', '{safe_content}')")
    except Exception as e:
        print(f"Error saving to chat history: {e}")

def check_internet():
    try:
        socket.setdefaulttimeout(3)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("8.8.8.8", 53))
        return True
    except socket.error:
        return False

def chat(user_message: str) -> str:
    if not check_internet():
        return "Offline mode active. Type 'help' for available commands."
        
    system_prompt = build_system_prompt()
    _init_memory_from_db()
    
    full_input = f"{system_prompt}\\n\\nUser Question: {user_message}"
    
    try:
        executor = get_agent_executor()
        response = executor.invoke({"input": full_input})
        agent_resp = response.get("output", "I encountered an error processing that.")
        
        _save_to_chat_history("user", user_message)
        _save_to_chat_history("agent", agent_resp)
        
        return agent_resp
    except Exception as e:
        return f"Error connecting to agent: {str(e)}"

def proactive_alert_message(fault_id: str, component: str, severity: str) -> str:
    """Generates a short opening message from the agent for a new alert."""
    try:
        prompt_text = f"You are the SysHealth+ AI. A new {severity} alert just fired for {component} (Fault ID: {fault_id}).\\nWrite a ONE SENTENCE summary of the issue, and ask if the user wants you to walk them through fixing it.\\nFormat: 'I detected an issue with your [component]. [one sentence summary]. Want me to walk you through fixing it?'\\nDo NOT write more than 2-3 sentences."
        
        response = llm.invoke(prompt_text)
        msg = response.content.strip()
        
        _init_memory_from_db()
        _save_to_chat_history("agent", msg)
        return msg
    except Exception as e:
        return f"I detected an issue with your {component}. Want me to walk you through fixing it?"

def export_repair_log(session_id: str = None) -> str:
    """Exports the current chat session to a TXT repair log file."""
    _init_memory_from_db()
    sid = session_id or globals().get("session_id", "default_session")
    path = os.path.join(DATA_DIR, f"repair_log_{sid}.txt")
    try:
        db_rec = os.path.join(DATA_DIR, "syshealth_records.duckdb")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"SysHealth+ Repair Log\n")
            f.write(f"Session ID: {sid}\n")
            f.write(f"Exported: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 60 + "\n\n")
            if os.path.exists(db_rec):
                import duckdb
                with duckdb.connect(db_rec, read_only=True) as con:
                    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
                    if "chat_history" in tables:
                        rows = con.execute(
                            f"SELECT role, content FROM chat_history WHERE session_id = '{sid}' ORDER BY ts ASC"
                        ).fetchall()
                        for role, content in rows:
                            f.write(f"[{role.upper()}]\n{content}\n\n")
        return path
    except Exception as e:
        return f"Export error: {str(e)}"
