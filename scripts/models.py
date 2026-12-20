from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir=".models")
TextCrossEncoder("Xenova/ms-marco-MiniLM-L-6-v2", cache_dir=".models")
