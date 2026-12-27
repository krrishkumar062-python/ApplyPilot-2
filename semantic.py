"""Local latent semantic analysis over a small, inspectable career corpus."""
import re
from collections import Counter
from functools import lru_cache

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
import numpy as np

# Each line supplies three short training documents about a family of tasks.
CORPUS = {
    "predictive modelling": "ml machine learning predictive modelling forecasting regression classification|classifier classify supervised learning prediction features sklearn scikit training|regression random forest xgboost sklearn forecasting classifiers prediction",
    "language processing": "nlp language processing sentiment text classification tokenization|transformers llm natural language processing text embeddings rag search|chatbot question answering sentiment summarization retrieval generative llms",
    "computer vision": "image recognition vision segmentation object detection|opencv computer vision image classification cnn detection|cnn pixels images yolo bounding boxes video recognition",
    "neural networks": "deep learning neural networks training pytorch|backpropagation neural network tensorflow keras gpu|deep neural models keras pytorch tensors optimization",
    "business intelligence": "power bi reporting dashboards visualization business intelligence|kpi chart reports excel dashboard analytics insights|tableau visualization metrics reports spreadsheet dashboards",
    "data preparation": "cleaning preprocessing wrangling pandas numpy data analysis|missing values clean datasets exploratory analysis pandas|eda data cleaning transformation csv dataframe manipulation",
    "relational data": "sql queries tables joins database relational|mysql sqlite postgresql sql storage schema indexing|relational databases query joins postgres records schema",
    "back-end development": "backend server api endpoints web services rest|flask django fastapi restful backend http server python|microservices api development endpoints authentication services",
    "front-end development": "frontend interface responsive ui web design|javascript html css browser layouts website frontend|react components responsive web client typescript angular",
    "automation": "automate automation repetitive tasks scripting python scripts|browser automation selenium playwright scripts workflow|scheduling repetitive tasks workflows scripting bots automate",
    "quality assurance": "software testing qa test cases bugs regression|pytest unit testing integration unittest validation|test automation quality assurance debugging defects testing",
    "cloud operations": "cloud infrastructure aws gcp azure servers deployment|devops docker kubernetes containers deployment linux ci cd|cloud provisioning infrastructure containers scaling terraform",
    "data engineering": "etl pipelines ingestion data warehouse orchestration|spark kafka streaming airflow pipelines batch|warehousing big data pipelines ingestion etl lake",
    "statistical analysis": "statistics probability experiment sampling inference|hypothesis testing significance experiments statistics statistical|probability distribution correlation sampling inference",
    "software engineering": "developer programming software development algorithms engineer|structures algorithms dsa problem solving coding engineering|git github collaboration review programming software version control",
    "mobile development": "android apps mobile kotlin development|ios swift smartphone mobile app|flutter mobile android dart applications",
    "design": "product design figma wireframes prototyping ux|user research interaction design usability prototype|ux figma visual mockups design wireframe",
    "marketing": "marketing content campaigns brand growth seo|social media audience copywriting promotion marketing|advertising digital campaigns acquisition marketing conversion",
}
def terms(text):
    return re.findall(r"[a-z][a-z0-9]+", text.lower())

docs = [terms(d) for group in CORPUS.values() for d in group.split("|")]
vocab = {w:i for i,w in enumerate(sorted({w for doc in docs for w in doc}))}
def counts(words):
    row = np.zeros(len(vocab))
    for word,n in Counter(words).items():
        if word in vocab:
            row[vocab[word]] = 1 + np.log(n)
    return row

def unit(v):
    return v / max(float(np.linalg.norm(v)), 1e-9)

matrix = np.stack([counts(doc) for doc in docs])
idf = 1 + np.log((1 + len(docs)) / (1 + (matrix > 0).sum(axis=0)))
matrix = np.stack([unit(row*idf) for row in matrix])
# Retain the leading singular vectors. Unseen wording can share a latent topic.
basis = np.linalg.svd(matrix, full_matrices=False)[2][:len(CORPUS)].T
centres = np.stack([unit(row) for row in (matrix @ basis).reshape(len(CORPUS),3,-1).mean(axis=1)])

@lru_cache(maxsize=512)
def embed(text):
    return unit((counts(terms(text))*idf) @ basis)

def similarity(a, b):
    return float(np.clip(embed(a) @ embed(b), 0, 1))

def shared(a, b):
    affinity = np.minimum(centres @ embed(a), centres @ embed(b))
    return [list(CORPUS)[i] for i in np.argsort(-affinity)[:3] if affinity[i] > .26]
