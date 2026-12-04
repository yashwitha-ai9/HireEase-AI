\# HireEase AI – Your Personal AI Interview Preparation Assistant



HireEase AI is an AI-powered interview preparation application designed to help students and job seekers prepare for technical interviews through resume analysis, personalized mock interviews, AI-generated feedback, and performance tracking.



\## Features



\- \*\*Resume Analysis:\*\* Upload a PDF resume and extract relevant information and skills.

\- \*\*Personalized Interview Questions:\*\* Generate interview questions based on the selected job role and uploaded resume.

\- \*\*General Interview Mode:\*\* Practice role-based interviews without using a resume.

\- \*\*Mock Interviews:\*\* Answer questions one by one and receive AI-generated feedback.

\- \*\*Adaptive Follow-up Questions:\*\* Generate follow-up questions based on previous answers.

\- \*\*Answer Evaluation:\*\* Evaluate relevance, clarity, completeness, strengths, and areas for improvement.

\- \*\*Performance Report:\*\* Review interview scores and feedback.

\- \*\*Interview History:\*\* Save, revisit, and continue previous interview sessions.

\- \*\*RAG-based Context Retrieval:\*\* Retrieve relevant resume information to support personalized questions and feedback.



\## Technologies Used



\- Python

\- Streamlit

\- Ollama

\- Qwen 2.5 (1.5B) – Local language model

\- all-MiniLM – Text embeddings

\- PyPDF

\- NumPy



\## Project Architecture



The application uses a modular architecture:
![HireEase AI Architecture](assets/Architecture.png)



\- `app.py` – Main Streamlit application and user interface.

\- `modules/resume\_analyzer.py` – PDF resume extraction and skill identification.

\- `modules/rag\_engine.py` – Text chunking, embeddings, similarity search, and context retrieval.

\- `modules/interview\_agent.py` – Interview question generation and follow-up questions.

\- `modules/evaluator.py` – AI-based answer evaluation and feedback.

\- `data/` – Local application data and saved interview sessions.

\- `assets/` – Application assets.

## Demo Video

Watch the project demonstration:

[▶ Watch HireEase AI Demo](demo/HireEase-AI-%20videoDemo.mp4)


\## Installation and Setup



\### 1. Clone the repository



```bash

git clone https://github.com/yashwitha-ai9/HireEase-AI.git

cd HireEase-AI

```



\### 2. Create and activate a virtual environment



```bash

python -m venv venv

```



Windows PowerShell:



```powershell

.\\venv\\Scripts\\Activate.ps1

```



\### 3. Install dependencies



```bash

pip install -r requirements.txt

```



\### 4. Install and start Ollama



Install Ollama from:



https://ollama.com/



Pull the required models:



```bash

ollama pull qwen2.5:1.5b

ollama pull all-minilm

```



Ensure the Ollama service is running.



\### 5. Run the application



```bash

python -m streamlit run app.py

```



The application will open in your browser.



\## How It Works



1\. Upload a PDF resume or choose general interview mode.

2\. Select a target job role and experience level.

3\. Generate interview questions using the local language model.

4\. Answer questions and receive AI-generated feedback.

5\. Respond to adaptive follow-up questions.

6\. Review scores and improvement suggestions in the Performance Report.

7\. Revisit previous sessions through Interview History.



\## Retrieval-Augmented Generation (RAG)



HireEase AI uses a RAG pipeline to provide resume-aware interview preparation:



1\. Extract text from the uploaded PDF.

2\. Divide the extracted text into smaller chunks.

3\. Generate embeddings using the all-MiniLM model through Ollama.

4\. Compare the query embedding with resume chunk embeddings using cosine similarity.

5\. Retrieve the most relevant chunks.

6\. Provide the retrieved context to the Qwen language model for question generation and feedback.



\## Privacy



\- The application uses locally running Ollama models.

\- Resume processing and interview data are stored locally.

\- The application does not require a paid external AI API.

\- Do not upload confidential personal information when sharing screenshots or demonstrations.



\## Future Enhancements



\- Improved resume skill extraction.

\- More interview categories and job roles.

\- Enhanced performance analytics.

\- Optional secure cloud deployment.

\- Additional language support.



\## Author



\*\*Salla Yashwitha\*\*



B.Tech Student | AI \& Generative AI Enthusiast



GitHub: https://github.com/yashwitha-ai9



\---



\*HireEase AI – Practice smarter. Prepare better. Build confidence.\*



