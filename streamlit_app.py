import os
import httpx
import streamlit as st
from dotenv import load_dotenv
from main import build_local_fallback_reply, ChatRequest

load_dotenv()

st.set_page_config(
    page_title="Dhansathi Guide AI",
    page_icon="🛡️",
    layout="wide",
)

st.title("🛡️ Dhansathi Guide AI")
st.caption("Digital Financial Literacy Assistant • Grounded in RBI, NPCI & NCFE Guidelines")

with st.sidebar:
    st.header("Settings & Quick Prompts")
    language = st.selectbox(
        "Preferred Language",
        ["English", "Hindi", "Hinglish", "Bengali"],
    )

    st.subheader("Quick Financial Checks")
    quick_prompt = None
    if st.button("🛡️ Safe UPI & QR Scam Protection", use_container_width=True):
        quick_prompt = "How do I send money safely via UPI, and what QR scams should I avoid?"
    if st.button("📊 Check Safe Loan Interest Rate", use_container_width=True):
        quick_prompt = "What is a safe interest rate for a personal loan? I earn ₹25,000/month and was offered 28% interest."
    if st.button("💰 Personalized 50-30-20 Budget", use_container_width=True):
        quick_prompt = "Help me plan a monthly budget for a ₹30,000 salary in a semi-urban city."
    if st.button("🚨 Fraud Helpline & KYC Link Check", use_container_width=True):
        quick_prompt = "Someone sent me a WhatsApp KYC update link asking for OTP. What should I do?"

    st.divider()
    st.warning(
        "**⚠️ Anti-Fraud Golden Rules**\n"
        "- Never enter your UPI PIN to **receive** money.\n"
        "- Never share OTP, PIN, CVV, or bank passwords.\n"
        "- Report cyber fraud immediately at **1930** or **cybercrime.gov.in**."
    )

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Namaste! Ask me anything in **English**, **Hindi**, **Hinglish**, or **Bengali** "
                "about using UPI safely, spotting online scams, checking fair loan interest rates, "
                "or planning your monthly 50-30-20 budget."
            ),
            "source": "Dhansathi RAG Knowledge Base",
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("source") and msg["role"] == "assistant":
            st.caption(f"Source: {msg['source']}")

def get_response(user_text: str, selected_lang: str) -> tuple[str, str]:
    use_live = os.getenv("USE_LIVE_WXO", "false").strip().lower() == "true"
    api_key = os.getenv("WATSONX_API_KEY", "").strip()
    agent_url = os.getenv("ORCHESTRATE_AGENT_URL", "").strip()

    if use_live and api_key and agent_url:
        try:
            resp = httpx.post(
                agent_url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={"input": {"text": f"[Preferred Language: {selected_lang}] {user_text}"}},
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
            reply = data.get("output", {}).get("text") or str(data)
            return reply, "IBM watsonx Orchestrate Live Agent"
        except Exception:
            pass

    fallback_reply = build_local_fallback_reply(
        ChatRequest(message=user_text, language=selected_lang)
    )
    return fallback_reply, "Dhansathi RAG Knowledge Base"

chat_input_text = st.chat_input("Ask about UPI, loans, scams, or budgeting...")
active_prompt = quick_prompt or chat_input_text

if active_prompt:
    st.session_state.messages.append({"role": "user", "content": active_prompt})
    with st.chat_message("user"):
        st.markdown(active_prompt)

    reply_text, source_label = get_response(active_prompt, language)
    st.session_state.messages.append(
        {"role": "assistant", "content": reply_text, "source": source_label}
    )
    with st.chat_message("assistant"):
        st.markdown(reply_text)
        st.caption(f"Source: {source_label}")