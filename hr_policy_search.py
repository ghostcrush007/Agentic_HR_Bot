from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.prompts import PromptTemplate
from langchain.chains import RetrievalQA
from langchain_groq import ChatGroq
from dotenv import load_dotenv
from langfuse import get_client

load_dotenv()
lf_client = get_client()
# ---------------- CONFIG ----------------
DB_DIR = "chroma_db/hr_policy"

def load_hr_policy_qa():
    # 1. Load embeddings
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

    # 2. Load ChromaDB
    vectorstore = Chroma(
        persist_directory=DB_DIR,
        embedding_function=embeddings
    )

    # 3. Create retriever
    retriever = vectorstore.as_retriever(search_kwargs={"k": 5})

    # 4. LLM (Groq)
    llm = ChatGroq(model="deepseek-r1-distill-llama-70b", temperature=0)

    # 5. Prompt Template
    template = """
    You are an HR assistant. Answer the user's question ONLY based on the HR Policy document.
    If the answer is not found in the policy, respond with: "I could not find this in the HR Policy."
    

    Context: {context}
    Question: {question}
    Answer:
    """
    prompt = PromptTemplate(
        input_variables=["context", "question"],
        template=template,
    )

    # 6. Create RetrievalQA chain
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        retriever=retriever,
        chain_type="stuff",
        chain_type_kwargs={"prompt": prompt},
        return_source_documents=True
    )

    return qa_chain


def search_hr_policy(query):
    qa_chain = load_hr_policy_qa()
    result = qa_chain.invoke({"query": query})
    
    # Extract response
    answer = result["result"]
    sources = [doc.metadata for doc in result["source_documents"]]
    # 👉 Langfuse trace for RAG response
    with lf_client.start_as_current_span(
    name="hr_policy_rag",
    input={
        "query": query,
        "retrieved_chunks": [doc.page_content for doc in result["source_documents"]],
    }
) as span:
        span.update(output={"answer": answer, "sources": sources})
        span.score(name="retrieved_k", value=len(result["source_documents"]), data_type="NUMERIC")
        # 2) did retrieval return something useful (simple boolean check)?
        span.score(name="context_available", value=1 if result["source_documents"] else 0, data_type="BOOLEAN")
        # 3) mark groundedness (rule-based now, can upgrade later with LLM-based check)
        if answer.strip() == "I could not find this in the HR Policy.":
            span.score(name="groundedness", value=0, data_type="BOOLEAN")
        else:
            span.score(name="groundedness", value=1, data_type="BOOLEAN")

    return answer, sources


if __name__ == "__main__":
    query = "What is the leave policy for employees?"
    answer, sources = search_hr_policy(query)
    print("Q:", query)
    print("A:", answer)
    print("Sources:", sources)
