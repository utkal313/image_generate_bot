# Image Processing Pipeline - Complete Workflow

## Architecture Overview

This document explains the complete flow of your image processing pipeline.

---

## Pipeline Stages

### Stage 1: Image Upload
**Endpoint:** `POST /upload-image` or `POST /upload-multiple-images`
- Upload images to Azure Blob Storage
- Stores images in: `images` container
- Returns: Image URLs

### Stage 2: Image Analysis & Summarization
**Endpoint:** `GET /analyze-images` or `GET /image-summaries/{container_name}`
- Fetches all images from blob storage
- Uses Azure OpenAI Vision (GPT-4o-mini) to analyze each image
- Generates summaries with:
  - Main subjects
  - Colors and composition
  - Description
  - Visible text
  - Context
- Stores summaries in: `image-summaries` container as JSON
- Returns: Summary URL and analysis results

### Stage 3: Generate Embeddings & Index
**Endpoint:** `POST /embed-and-index` or `POST /embed-and-index/{summary_file}`
- Fetches summaries from blob storage (image-summaries container)
- Generates embeddings using: `text-embedding-ada-002` model
- Creates search documents with:
  - Image name and URL
  - Summary text
  - Full summary JSON
  - Embedding vector
  - Analysis timestamp
  - Index timestamp
- Uploads to Azure AI Search: `multimodal-rag-index_2`
- Returns: Embedding creation and indexing results

---

## Data Flow Diagram

```
┌─────────────────┐
│  Upload Images  │
│   (User Input)  │
└────────┬────────┘
         │
         ▼
┌──────────────────────────────┐
│  Store in Blob Storage       │
│  Container: images           │
│  (JPG, PNG, GIF, etc)        │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────────┐
│  Analyze with Vision API     │
│  (Azure OpenAI GPT-4o-mini)  │
│  Generate Summaries          │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────────┐
│  Store Summaries in Blob     │
│  Container: image-summaries  │
│  Format: JSON                │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────────┐
│  Generate Embeddings         │
│  Model: text-embedding-ada   │
│  -002                        │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────────┐
│  Index in Azure AI Search    │
│  Index: multimodal-rag-      │
│  index_2                     │
│  Fields: URL, Summary,       │
│          Embedding Vector    │
└──────────────────────────────┘
```

---

## API Endpoints Summary

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/upload-image` | POST | Upload single image |
| `/upload-multiple-images` | POST | Upload multiple images |
| `/delete-image/{blob_name}` | DELETE | Delete image from storage |
| `/analyze-images` | GET | Analyze all images and generate summaries |
| `/image-summaries/{container_name}` | GET | Get summaries for specific container |
| `/embed-and-index` | POST | Generate embeddings and index (latest summaries) |
| `/embed-and-index/{summary_file}` | POST | Generate embeddings and index (specific file) |
| `/health` | GET | Health check |

---

## Configuration Required (.env)

```env
# Azure OpenAI - Vision & Embeddings
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_ENDPOINT=<your-endpoint>
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o-mini
AZURE_OPENAI_API_VERSION=2025-01-01-preview

# Azure AI Search - Indexing
AZURE_SEARCH_ENDPOINT=<your-endpoint>
AZURE_SEARCH_KEY=<your-key>
AZURE_SEARCH_INDEX_NAME=multimodal-rag-index_2

# Azure Storage - Blob Storage
AZURE_STORAGE_CONNECTION_STRING=<your-connection-string>
AZURE_CONTAINER_NAME=images
AZURE_SUMMARIES_CONTAINER_NAME=image-summaries
```

---

## Example Usage Flow

### 1. Upload Images
```bash
curl -X POST "http://localhost:8000/upload-image" \
  -F "file=@image.jpg"
```

### 2. Analyze Images
```bash
curl -X GET "http://localhost:8000/analyze-images"
```

### 3. Generate Embeddings & Index
```bash
curl -X POST "http://localhost:8000/embed-and-index"
```

---

## File Structure

```
image_generate_bot/
├── main.py                 # FastAPI application & endpoints
├── azure_config.py         # Azure configuration & client initialization
├── image_analyzer.py       # Image analysis & summarization logic
├── embeddings.py           # Embedding generation & indexing logic
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables
└── .venv/                  # Virtual environment
```

---

## Module Descriptions

### main.py
- FastAPI application setup
- HTTP endpoints for upload, analysis, and embedding
- Request/response handling

### azure_config.py
- Azure Blob Storage client configuration
- Container management
- Connection string validation

### image_analyzer.py
- Image listing from blob storage
- Azure OpenAI Vision API calls
- Summary generation and storage
- Summary file management

### embeddings.py
- Summary fetching from blob storage
- Embedding generation using text-embedding-ada-002
- Azure AI Search document preparation
- Document indexing in Azure AI Search

---

## Key Features

✅ **Multi-image support** - Upload and process multiple images  
✅ **Vision AI analysis** - AI-powered image summarization  
✅ **Semantic search** - Embedding-based indexing  
✅ **Error handling** - Comprehensive error management  
✅ **Modular design** - Separated concerns for maintainability  
✅ **Async support** - FastAPI async/await for performance  

---

## Next Steps

1. Ensure all Azure services are provisioned and credentials are in .env
2. Start the server: `uvicorn main:app --reload`
3. Upload images via the upload endpoints
4. Call analyze-images to generate summaries
5. Call embed-and-index to create embeddings and index them
6. Query Azure AI Search index for semantic search capabilities
