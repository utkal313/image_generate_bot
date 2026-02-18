"""
Azure Configuration Module
Handles all Azure Blob Storage configuration and client initialization
"""

import os
from azure.storage.blob import BlobServiceClient
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Azure Blob Storage Configuration
AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
AZURE_STORAGE_ACCOUNT_URL = os.getenv("AZURE_STORAGE_ACCOUNT_URL")
AZURE_CONTAINER_NAME = os.getenv("AZURE_CONTAINER_NAME", "images")

# Validation constants
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


def get_blob_service_client() -> BlobServiceClient:
    """
    Initialize and return Azure Blob Service Client
    
    Supports two authentication methods:
    1. Connection String (AZURE_STORAGE_CONNECTION_STRING)
    2. DefaultAzureCredential with Account URL (for managed identity)
    
    Returns:
        BlobServiceClient: Configured Azure Blob Service Client
        
    Raises:
        ValueError: If neither connection string nor account URL is configured
    """
    if AZURE_STORAGE_CONNECTION_STRING:
        return BlobServiceClient.from_connection_string(
            AZURE_STORAGE_CONNECTION_STRING
        )
    elif AZURE_STORAGE_ACCOUNT_URL:
        return BlobServiceClient(
            account_url=AZURE_STORAGE_ACCOUNT_URL,
            credential=DefaultAzureCredential()
        )
    else:
        raise ValueError(
            "Azure configuration is missing. Please set either "
            "AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_ACCOUNT_URL in .env file"
        )


def get_container_client():
    """
    Get Azure Blob Container Client
    
    Returns:
        ContainerClient: Configured container client for the specified container
        
    Raises:
        Exception: If container client initialization fails
    """
    blob_service_client = get_blob_service_client()
    return blob_service_client.get_container_client(container=AZURE_CONTAINER_NAME)


def ensure_container_exists():
    """
    Ensure the Azure Blob Storage container exists, create if it doesn't
    
    Returns:
        bool: True if container exists or was created successfully
        
    Raises:
        Exception: If container creation fails
    """
    try:
        container_client = get_container_client()
        container_client.get_container_properties()
        print(f"Container '{AZURE_CONTAINER_NAME}' already exists")
        return True
    except Exception as e:
        if "ContainerNotFound" in str(e):
            try:
                blob_service_client = get_blob_service_client()
                blob_service_client.create_container(name=AZURE_CONTAINER_NAME)
                print(f"Container '{AZURE_CONTAINER_NAME}' created successfully")
                return True
            except Exception as create_error:
                print(f"Failed to create container: {str(create_error)}")
                raise
        else:
            raise


def validate_configuration() -> bool:
    """
    Validate Azure configuration
    
    Returns:
        bool: True if configuration is valid
        
    Raises:
        ValueError: If configuration is invalid
    """
    if not AZURE_STORAGE_CONNECTION_STRING and not AZURE_STORAGE_ACCOUNT_URL:
        raise ValueError(
            "Azure Blob Storage is not configured. "
            "Please set AZURE_STORAGE_CONNECTION_STRING or AZURE_STORAGE_ACCOUNT_URL in .env file"
        )
    
    if not AZURE_CONTAINER_NAME:
        raise ValueError("AZURE_CONTAINER_NAME is not set in .env file")
    
    return True
