print(__name__)
qa_chain_global = None
""" from itertools import chain """

import shutil
from stat import S_IWRITE
from flask import Flask, request, jsonify
import os
""" from unittest import result """
""" from xml.dom.minidom import Document  """
from dotenv import load_dotenv
from langchain_community.document_loaders import GitLoader 
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.prompts import PromptTemplate
from langchain.chains import RetrievalQA
from langchain_groq import ChatGroq

from langchain.schema import BaseRetriever
from langchain_core.documents import Document
from typing import List,Any

def get_file_score(path):
    path = path.lower().replace("\\", "/")
    parts = path.split("/")
    filename = parts[-1]

    score  = 1

    if filename.endswith((".js", ".jsx", ".ts", ".tsx", ".py", ".java", ".cpp")):
        score += 2

    if any ( x in filename for x in["main", "app", "index"]):
        score += 2
        
    if any(part in["node_modules", ".git", "dist", "build"] for part in parts ):
        score -= 5

    if filename in ["package-lock.json", "yarn.lock"]:
        score -= 5

    return score

load_dotenv()

app = Flask(__name__)

def remove_readonly(func, path, _):
    os.chmod(path, S_IWRITE)
    func(path)


def load_repo(repo_url):

    repo_path = "./repo"

    if os.path.exists(repo_path):
        shutil.rmtree(repo_path, onexc = remove_readonly)
    
    loader = GitLoader(
        clone_url=repo_url,
        repo_path= repo_path,
        branch="main",
        file_filter=lambda f: f.endswith((
            ".py", ".js", ".java", ".ts", ".cpp",
            ".html", ".css",
            ".json", ".md", ".txt",
            ".yml", ".yaml",
            ".sql"
            ))
            and "node_modules" not in f 
            and "package-lock.json" not in f 
            and "package.json" not in f 
            and "yarn.lock" not in f
            and ".git" not in f  
    )

    documents = loader.load()

    for doc in documents:
        path = doc.metadata.get("source", "")
        doc.metadata["score"] = get_file_score(path)

    print(f"Loaded {len(documents)} documents")
    return documents
    


def split_documents(documents):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size = 1500,
        chunk_overlap = 200
    )

    return splitter.split_documents(documents)
    

def create_vector_db(chunks):
    embeddings = HuggingFaceEmbeddings()
    db = FAISS.from_documents(chunks, embeddings)
    return db

class SmartRetriever(BaseRetriever):
    db: Any

    def _get_relevant_documents(self, query: str) -> List[Document]:
        docs  = self.db.similarity_search(query, k=10)

        docs = [d for d in docs if d.metadata.get("score", 1) > 0]

        docs  = sorted(
            docs, 
            key = lambda x: x.metadata.get("score", 1),
            reverse=True
        )
        return docs[:5]


def create_qa_chain(db):

    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY")
    )

    prompt = PromptTemplate(
        template="""
You are a senior software engineer.

Analyze the repository code and answer clearly.

Focus on:
- Important files only
- Ignore configs, lockfiles, dependencies

Provide:
1. Simple explanation
2. Technical explanation
3. Key components involved

Context:
{context}

Question:
{question}
""",
        input_variables=["context", "question"]
    )

    retriever = SmartRetriever(db = db)

    qa_chain = RetrievalQA.from_chain_type(
        llm= llm,
        retriever=retriever,
        return_source_documents = True,
        chain_type_kwargs={
            "prompt": prompt,
            "document_variable_name": "context"
        }
    )

    return qa_chain

@app.route("/analyze", methods = ["POST"])
def analyze():
    global qa_chain_global
    repo_url  = request.json.get("repo_url")

    doc = load_repo(repo_url)
    chunk = split_documents(doc)

    if len(chunk) == 0:
        return jsonify({"analysis": "No valid files found."})

    db = create_vector_db(chunk)
    qa_chain_global = create_qa_chain(db)

    result = qa_chain_global.invoke({
        "query": "analyze the entire repository and generate a detailed report."
    })

    return jsonify({"analysis":  result["result"]})

@app.route("/ask", methods =["POST"])
def ask():
    global qa_chain_global
    if qa_chain_global is None:
        return jsonify({"answer": "Please analyze the repository first. "})
    
    data = request.get_json(force = True)
    query = data.get("query")
    

    result = qa_chain_global.invoke({"query":query})

    return jsonify({
        "answer": result["result"]
    })


if __name__ == "__main__":
    print("Starting the Flask Serevr")
    app.run(host="127.0.0.1",port = 5000, debug=False)