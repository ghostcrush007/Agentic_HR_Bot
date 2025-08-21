import pdfplumber
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

# ---------------- CONFIG ----------------
PDF_PATH = r"C:\HR Policy\hr_policy.pdf"
DB_DIR = "chroma_db/hr_policy"

def create_hr_policy_vectorstore():
    # 1. Extract text using pdfplumber
    text = ""
    with pdfplumber.open(PDF_PATH) as pdf:
        for page in pdf.pages:
            text += page.extract_text() + "\n"

    # 2. Split text into chunks
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100
    )
    docs = text_splitter.create_documents([text])

    # 3. Create embeddings
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

    # 4. Store in ChromaDB
    vectorstore = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        persist_directory=DB_DIR
    )

    vectorstore.persist()
    print("✅ HR Policy vectorstore created at:", DB_DIR)


if __name__ == "__main__":
    create_hr_policy_vectorstore()
