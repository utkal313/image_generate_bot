"""
Embeddings Module
Handles fetching summaries from blob storage, generating embeddings, 
and storing them in Azure AI Search
"""

import os
import json
import uuid
from datetime import datetime
from azure.storage.blob import BlobServiceClient
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
from azure.core.credentials import AzureKeyCredential
from openai import AzureOpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_EMBEDDING_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-ada-002")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

# Azure AI Search Configuration
AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_KEY = os.getenv("AZURE_SEARCH_KEY")
AZURE_SEARCH_INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "multimodal-rag-index_2")

# Azure Storage Configuration
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
SUMMARIES_CONTAINER_NAME = os.getenv("AZURE_SUMMARIES_CONTAINER_NAME", "image-summaries")


def get_openai_client():
    """Initialize Azure OpenAI client"""
    return AzureOpenAI(
        api_key=AZURE_OPENAI_API_KEY,
        api_version=AZURE_OPENAI_API_VERSION,
        azure_endpoint=AZURE_OPENAI_ENDPOINT
    )


def get_blob_service_client():
    """Initialize Azure Blob Service Client"""
    return BlobServiceClient.from_connection_string(
        AZURE_STORAGE_CONNECTION_STRING
    )


def get_search_client():
    """Initialize Azure Search Client"""
    return SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=AZURE_SEARCH_INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )


def get_search_index_client():
    """Initialize Azure Search Index Client"""
    return SearchIndexClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        credential=AzureKeyCredential(AZURE_SEARCH_KEY)
    )


def create_search_index():
    """
    Create Azure AI Search index with proper schema for embeddings
    
    Returns:
        bool: True if index created or already exists
    """
    try:
        index_client = get_search_index_client()
        
        # Check if index already exists
        try:
            index_client.get_index(AZURE_SEARCH_INDEX_NAME)
            print(f"Index '{AZURE_SEARCH_INDEX_NAME}' already exists")
            return True
        except:
            # Index doesn't exist, create it
            print(f"Creating index '{AZURE_SEARCH_INDEX_NAME}'...")
        
        # Define index fields
        fields = [
            SimpleField(
                name="id",
                type=SearchFieldDataType.String,
                key=True,
                filterable=True,
            ),
            SearchableField(
                name="image_name",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
            ),
            SearchableField(
                name="image_url",
                type=SearchFieldDataType.String,
                filterable=True,
            ),
            SearchableField(
                name="summary",
                type=SearchFieldDataType.String,
                analyzer_name="en.microsoft",
            ),
            SearchableField(
                name="summary_full",
                type=SearchFieldDataType.String,
                analyzer_name="en.microsoft",
            ),
            SearchField(
                name="embedding",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=1536,
                vector_search_profile_name="myHnswProfile",
            ),
            SimpleField(
                name="analyzed_at",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
            ),
            SimpleField(
                name="indexed_at",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
            ),
            SimpleField(
                name="status",
                type=SearchFieldDataType.String,
                filterable=True,
            ),
        ]
        
        # Configure vector search
        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(name="myHnsw"),
            ],
            profiles=[
                VectorSearchProfile(
                    name="myHnswProfile",
                    algorithm_configuration_name="myHnsw",
                ),
            ],
        )
        
        # Create index
        index = SearchIndex(
            name=AZURE_SEARCH_INDEX_NAME,
            fields=fields,
            vector_search=vector_search,
        )
        
        result = index_client.create_index(index)
        print(f"Index '{AZURE_SEARCH_INDEX_NAME}' created successfully")
        return True
        
    except Exception as e:
        if "already exists" not in str(e):
            print(f"Warning: Failed to create index: {str(e)}")
        return False


def generate_embeddings(text: str) -> list:
    """
    Generate embeddings for text using Azure OpenAI's text-embedding-ada-002 model
    
    Args:
        text: Text to generate embeddings for
        
    Returns:
        list: Embedding vector (list of floats)
    """
    try:
        client = get_openai_client()
        
        response = client.embeddings.create(
            input=text,
            model=AZURE_OPENAI_EMBEDDING_DEPLOYMENT
        )
        
        # Extract embedding from response
        embedding = response.data[0].embedding
        return embedding
        
    except Exception as e:
        raise Exception(f"Failed to generate embeddings: {str(e)}")


def fetch_summaries_from_blob(summary_file_name: str = None) -> list:
    """
    Fetch image summaries from blob storage
    
    Args:
        summary_file_name: Specific summary file to fetch (optional)
                          If not provided, fetches the latest one
        
    Returns:
        list: List of image summaries with image_name, image_url, summary
    """
    try:
        blob_service_client = get_blob_service_client()
        container_client = blob_service_client.get_container_client(
            container=SUMMARIES_CONTAINER_NAME
        )
        
        # If no specific file provided, get the latest one
        if not summary_file_name:
            blobs = list(container_client.list_blobs())
            if not blobs:
                raise Exception(f"No summary files found in {SUMMARIES_CONTAINER_NAME} container")
            
            # Sort by creation time and get latest
            latest_blob = sorted(blobs, key=lambda b: b.creation_time, reverse=True)[0]
            summary_file_name = latest_blob.name
        
        # Download the summary file
        blob_client = container_client.get_blob_client(summary_file_name)
        blob_data = blob_client.download_blob().readall()
        
        # Parse JSON
        summaries = json.loads(blob_data.decode('utf-8'))
        
        return summaries
        
    except Exception as e:
        raise Exception(f"Failed to fetch summaries from blob storage: {str(e)}")


def prepare_search_document(summary_item: dict, embedding: list) -> dict:
    """
    Prepare a document for Azure AI Search
    
    Args:
        summary_item: Summary item from blob storage
        embedding: Embedding vector
        
    Returns:
        dict: Search document ready for upload
    """
    doc_id = str(uuid.uuid4())
    
    # Extract summary text for display
    summary_data = summary_item.get("summary", {})
    if isinstance(summary_data, dict):
        summary_text = summary_data.get("description", json.dumps(summary_data))
    else:
        summary_text = str(summary_data)
    
    document = {
        "id": doc_id,
        "image_name": summary_item.get("image_name", ""),
        "image_url": summary_item.get("image_url", ""),
        "summary": summary_text,
        "summary_full": json.dumps(summary_item.get("summary", {})),
        "embedding": embedding,
        "analyzed_at": summary_item.get("analyzed_at", datetime.now().isoformat()),
        "indexed_at": datetime.now().isoformat(),
        "status": summary_item.get("status", "unknown")
    }
    
    return document


def upload_to_search_index(documents: list) -> dict:
    """
    Upload documents with embeddings to Azure AI Search
    
    Args:
        documents: List of documents to upload
        
    Returns:
        dict: Upload result with success and failed count
    """
    try:
        search_client = get_search_client()
        
        # Upload documents
        result = search_client.upload_documents(documents)
        
        # Count successes and failures
        successful = sum(1 for r in result if r.succeeded)
        failed = len(result) - successful
        
        return {
            "total_documents": len(documents),
            "successful_uploads": successful,
            "failed_uploads": failed,
            "upload_results": [
                {
                    "doc_id": r.key,
                    "succeeded": r.succeeded,
                    "error_message": getattr(r, "error_message", None)
                }
                for r in result
            ]
        }
        
    except Exception as e:
        raise Exception(f"Failed to upload documents to search index: {str(e)}")


def embed_and_index_summaries(summary_file_name: str = None) -> dict:
    """
    Main function: Fetch summaries, generate embeddings, and index them
    
    Args:
        summary_file_name: Specific summary file to process (optional)
        
    Returns:
        dict: Processing result with embeddings created and indexed count
    """
    try:
        # Create index if it doesn't exist
        print(f"Ensuring index '{AZURE_SEARCH_INDEX_NAME}' exists...")
        create_search_index()
        
        print(f"Fetching summaries from blob storage ({SUMMARIES_CONTAINER_NAME})...")
        summaries = fetch_summaries_from_blob(summary_file_name)
        
        if not summaries:
            return {
                "status": "completed",
                "total_summaries": 0,
                "embeddings_created": 0,
                "indexed_documents": 0,
                "message": "No summaries found to process"
            }
        
        print(f"Found {len(summaries)} summaries. Generating embeddings...")
        
        documents_to_index = []
        embedding_errors = []
        
        # Process each summary
        for idx, summary_item in enumerate(summaries):
            try:
                # Skip failed analyses
                if summary_item.get("status") == "failed":
                    print(f"  Skipping failed analysis: {summary_item.get('image_name')}")
                    continue
                
                # Extract text to embed
                summary_data = summary_item.get("summary", {})
                if isinstance(summary_data, dict):
                    # Combine all text fields into a single string for embedding
                    text_parts = [
                        str(summary_data.get("description", "")),
                        str(summary_data.get("main_subjects", "")),
                        str(summary_data.get("colors", "")),
                        str(summary_data.get("context", ""))
                    ]
                    text_to_embed = " ".join([t for t in text_parts if t])
                else:
                    text_to_embed = str(summary_data)
                
                # Generate embedding
                print(f"  Generating embedding for: {summary_item.get('image_name')}")
                embedding = generate_embeddings(text_to_embed)
                
                # Prepare document for search index
                document = prepare_search_document(summary_item, embedding)
                documents_to_index.append(document)
                
            except Exception as e:
                error_msg = f"Error processing {summary_item.get('image_name')}: {str(e)}"
                print(f"  ❌ {error_msg}")
                embedding_errors.append(error_msg)
        
        if not documents_to_index:
            return {
                "status": "failed",
                "total_summaries": len(summaries),
                "embeddings_created": 0,
                "indexed_documents": 0,
                "errors": embedding_errors,
                "message": "No valid summaries to embed"
            }
        
        print(f"\nUploading {len(documents_to_index)} documents to Azure AI Search...")
        upload_result = upload_to_search_index(documents_to_index)
        
        return {
            "status": "completed",
            "total_summaries": len(summaries),
            "embeddings_created": len(documents_to_index),
            "indexed_documents": upload_result["successful_uploads"],
            "failed_uploads": upload_result["failed_uploads"],
            "upload_results": upload_result["upload_results"],
            "errors": embedding_errors,
            "processed_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise Exception(f"Failed to embed and index summaries: {str(e)}")


def validate_configuration() -> bool:
    """
    Validate that all required Azure configurations are present
    
    Returns:
        bool: True if configuration is valid
        
    Raises:
        ValueError: If configuration is missing
    """
    required_vars = [
        ("AZURE_OPENAI_API_KEY", AZURE_OPENAI_API_KEY),
        ("AZURE_OPENAI_ENDPOINT", AZURE_OPENAI_ENDPOINT),
        ("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", AZURE_OPENAI_EMBEDDING_DEPLOYMENT),
        ("AZURE_SEARCH_ENDPOINT", AZURE_SEARCH_ENDPOINT),
        ("AZURE_SEARCH_KEY", AZURE_SEARCH_KEY),
        ("AZURE_SEARCH_INDEX_NAME", AZURE_SEARCH_INDEX_NAME),
        ("AZURE_STORAGE_CONNECTION_STRING", AZURE_STORAGE_CONNECTION_STRING),
    ]
    
    missing = [var for var, value in required_vars if not value]
    
    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}"
        )
    
    return True


def search_similar_images(query_embedding: list, top_k: int = 5) -> dict:
    """
    Search for similar images in Azure AI Search using vector similarity
    
    Args:
        query_embedding: Embedding vector from user image
        top_k: Number of similar images to return (default: 5)
        
    Returns:
        dict: Similar images with scores and details
    """
    try:
        search_client = get_search_client()
        
        # Perform vector search
        results = search_client.search(
            search_text=None,
            vector_queries=[
                {
                    "kind": "vector",
                    "k": top_k,
                    "fields": "embedding",
                    "vector": query_embedding,
                }
            ],
            select=["id", "image_name", "image_url", "summary", "analyzed_at", "status"],
            top=top_k,
        )
        
        # Format results
        similar_images = []
        for result in results:
            similar_images.append({
                "image_name": result.get("image_name", ""),
                "image_url": result.get("image_url", ""),
                "summary": result.get("summary", ""),
                "analyzed_at": result.get("analyzed_at", ""),
                "status": result.get("status", ""),
                "similarity_score": result.get("@search.score", 0),
                "document_id": result.get("id", ""),
            })
        
        return {
            "total_results": len(similar_images),
            "similar_images": similar_images,
        }
        
    except Exception as e:
        raise Exception(f"Failed to search similar images: {str(e)}")
