# Dhansathi Guide — AI Agent for Digital Financial Literacy (RAG-Powered)

An AI-driven Digital Financial Literacy assistant built using **IBM watsonx Orchestrate**, **Retrieval-Augmented Generation (RAG)**, and **FastAPI**. It helps users safely navigate UPI payments, detect online scams, evaluate fair loan interest rates, and create localized 50-30-20 budgets across multiple languages.

## Features
- **RAG-Grounded Knowledge Base:** Retrieves verified rules from RBI, NPCI, and NCFE guidelines.
- **Personalized Financial Evaluation:** Evaluates loan interest rates and EMI-to-income affordability (35%–40% safe threshold) and builds localized 50-30-20 budget plans.
- **Anti-Fraud & Scam Guardrails:** Flags QR collect-request scams, fake KYC links, and predatory loan apps while directing victims to India's **1930** cybercrime helpline.
- **Multilingual Support:** Responds in English, Hindi, Hinglish, and Bengali.

## How to Run Locally
1. Install backend dependencies:
   ```bash
   cd backend
   pip install -r requirements.txt