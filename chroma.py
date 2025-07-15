import chromadb
from chromadb.utils import embedding_functions
import pandas as pd
import os
from dotenv import load_dotenv

# Load .env variables
load_dotenv()

client = chromadb.Client()
embedder = embedding_functions.OpenAIEmbeddingFunction(api_key=os.getenv("OPENAI_API_KEY"))
collection = client.get_or_create_collection(name="company_info", embedding_function=embedder)

# Read CSV
df = pd.read_csv("calculations.csv")
df['代號'] = df['代號'].astype(str)

# Drop rows missing key fields
df = df[df[['代號', '名稱']].notna().all(axis=1)]

# Prepare batch data
documents = []
metadatas = []
ids = []

for _, row in df.iterrows():
    stock_id = row.get('代號', 'N/A')
    name = row.get('名稱', 'N/A')

    doc = f"""
    公司名稱：{name}（代號 {stock_id}）
    五年平均配息率：{row.get('五年均配息率', 'N/A')}
    去年EPS：{row.get('去年EPS', 'N/A')}，今年預估EPS：{row.get('預估EPS', 'N/A')}
    去年配息：{row.get('去年配息', 'N/A')}，今年預估配息：{row.get('今年配息', 'N/A')}
    股數（張）：{row.get('股數（張）', 'N/A')}
    本文為系統分析結果，僅供參考。
    """

    documents.append(doc)
    metadatas.append({"代號": stock_id, "名稱": name})
    ids.append(stock_id)

print(f"Inserting {len(ids)} entries into ChromaDB...")
collection.add(documents=documents, metadatas=metadatas, ids=ids)

print("ChromaDB population complete.")