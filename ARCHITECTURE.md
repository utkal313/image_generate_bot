
╔═══════════════════════════════════════════════════════════════╗
║                    IMAGE PROCESSING PIPELINE                  ║
╚═══════════════════════════════════════════════════════════════╝

┌─────────────────────────────────────────────────────────────────┐
│ STAGE 1: IMAGE UPLOAD (azure_config.py + main.py)              │
│─────────────────────────────────────────────────────────────────│
│                                                                  │
│  User ──[Upload Image]──> FastAPI Endpoint                     │
│                             │                                   │
│                             ▼                                   │
│                    Validate File Type & Size                    │
│                             │                                   │
│                             ▼                                   │
│                    Store in Azure Blob Storage                  │
│                    Container: "images"                          │
│                             │                                   │
│                             ▼                                   │
│                    Return Image URL to User                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│ STAGE 2: IMAGE ANALYSIS (image_analyzer.py)                    │
│─────────────────────────────────────────────────────────────────│
│                                                                  │
│  User ──[Request Analysis]──> /analyze-images Endpoint         │
│                                   │                             │
│                                   ▼                             │
│                           List All Images from Blob             │
│                           Container: "images"                   │
│                                   │                             │
│                                   ▼                             │
│  For Each Image:                                                │
│  ├─ Get Image URL                                              │
│  ├─ Call Azure OpenAI Vision API (GPT-4o-mini)                │
│  ├─ Generate Summary:                                          │
│  │   • Main subjects                                           │
│  │   • Colors & composition                                    │
│  │   • Full description                                        │
│  │   • Visible text                                            │
│  │   • Context/Use case                                        │
│  └─ Collect Results                                            │
│                                   │                             │
│                                   ▼                             │
│                    Store Summaries JSON in Blob                 │
│                    Container: "image-summaries"                 │
│                    File: summaries_TIMESTAMP.json               │
│                                   │                             │
│                                   ▼                             │
│         Return Summaries + Blob URL to User                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│ STAGE 3: EMBEDDINGS & INDEXING (embeddings.py)                │
│─────────────────────────────────────────────────────────────────│
│                                                                  │
│  User ──[Request Indexing]──> /embed-and-index Endpoint        │
│                                   │                             │
│                                   ▼                             │
│            Fetch Latest Summary File from Blob                  │
│            Container: "image-summaries"                         │
│                                   │                             │
│                                   ▼                             │
│  For Each Summary:                                              │
│  ├─ Extract Summary Text                                       │
│  ├─ Call Azure OpenAI Embeddings API                           │
│  │   Model: text-embedding-ada-002                             │
│  │   Output: Vector (1536 dimensions)                          │
│  ├─ Create Search Document:                                    │
│  │   {                                                         │
│  │     "id": "unique-id",                                      │
│  │     "image_name": "file.jpg",                               │
│  │     "image_url": "https://...",                             │
│  │     "summary": "text summary",                              │
│  │     "embedding": [0.123, 0.456, ..., 0.789],               │
│  │     "indexed_at": "2026-01-28...",                          │
│  │     "status": "success"                                     │
│  │   }                                                         │
│  └─ Collect Documents                                          │
│                                   │                             │
│                                   ▼                             │
│            Upload Documents to Azure AI Search                  │
│            Index: "multimodal-rag-index_2"                     │
│                                   │                             │
│                                   ▼                             │
│       Return Upload Status (Success/Failed Counts)              │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Structure Through Pipeline

### Step 1: Uploaded Image
```
File: apple.jpg → Blob Storage
├── Container: images
└── URL: https://financial1001.blob.core.windows.net/images/20260128_112340_70cd1eb9_apple.jpg
```

### Step 2: Generated Summary
```
JSON in Blob Storage
├── Container: image-summaries
├── File: summaries_20260128_114612.json
└── Content:
    {
      "image_name": "20260128_112340_70cd1eb9_apple.jpg",
      "image_url": "https://financial1001.blob.core.windows.net/images/...",
      "summary": {
        "main_subjects": "Red apple, wooden table",
        "colors": "Red, brown, natural wood tones",
        "description": "A fresh red apple on a wooden table...",
        "visible_text": "None",
        "context": "Food photography, product shot"
      },
      "analyzed_at": "2026-01-28T11:45:09.992145",
      "status": "success"
    }
```

### Step 3: Indexed Document with Embedding
```
Azure AI Search Index
├── Index Name: multimodal-rag-index_2
└── Document:
    {
      "id": "a1b2c3d4",
      "image_name": "20260128_112340_70cd1eb9_apple.jpg",
      "image_url": "https://financial1001.blob.core.windows.net/images/...",
      "summary": "A fresh red apple on a wooden table...",
      "embedding": [0.0123, -0.0456, 0.0789, ..., -0.1234],  ← 1536-dim vector
      "indexed_at": "2026-01-28T11:47:23.854321",
      "status": "success"
    }
```

---

## Azure Services Used

| Service | Purpose | Configuration |
|---------|---------|---|
| **Azure Blob Storage** | Image & summary storage | `AZURE_STORAGE_CONNECTION_STRING` |
| **Azure OpenAI (Vision)** | Image analysis | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_CHAT_DEPLOYMENT` |
| **Azure OpenAI (Embeddings)** | Text embeddings | `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` (text-embedding-ada-002) |
| **Azure AI Search** | Vector search indexing | `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX_NAME` |

---

## Processing Workflow Example

### Example: Upload and Process a Fruit Image

```
1. UPLOAD
   POST /upload-image
   Input: apple.jpg
   Output: 
   {
     "blob_url": "https://financial1001.blob.core.windows.net/images/20260128_112340_70cd1eb9_apple.jpg"
   }

2. ANALYZE
   GET /analyze-images
   Processing:
   - Fetches apple.jpg from blob storage
   - Sends to Azure OpenAI Vision API
   - Gets detailed analysis
   
   Output:
   {
     "total_images": 1,
     "analyzed_images": 1,
     "summaries": [
       {
         "image_name": "apple.jpg",
         "image_url": "https://...",
         "summary": {
           "main_subjects": "Red apple",
           "colors": "Bright red",
           "description": "A vibrant red apple...",
           "visible_text": "None",
           "context": "Food photography"
         }
       }
     ],
     "summary_file_url": "https://financial1001.blob.core.windows.net/image-summaries/summaries_20260128_114612.json"
   }

3. EMBED & INDEX
   POST /embed-and-index
   Processing:
   - Fetches summaries_20260128_114612.json from blob
   - For "A vibrant red apple..." → generates embedding vector
   - Creates document with embedding vector
   - Uploads to Azure AI Search
   
   Output:
   {
     "status": "completed",
     "total_summaries": 1,
     "embeddings_created": 1,
     "indexed_documents": 1,
     "processed_at": "2026-01-28T11:47:23.854321"
   }

4. SEARCH (Ready for semantic search!)
   - Embedding vector is now searchable in Azure AI Search
   - Can find similar images using semantic similarity
   - Example: "red fruit" query will match the apple image
```

---

## Key Advantages of This Architecture

✅ **Separation of Concerns** - Each module has single responsibility  
✅ **Scalability** - Can process thousands of images  
✅ **Semantic Search** - Embeddings enable meaningful search  
✅ **Reusability** - Modules can be used independently  
✅ **Error Tracking** - Detailed status for each image  
✅ **Auditability** - Timestamps and status tracking throughout  
