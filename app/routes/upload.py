import uuid
import tempfile

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from app.services.supabase_service import supabase
from app.services.cloudinary_service import upload_chunk_to_cloudinary

router = APIRouter()

class InitUploadRequest(BaseModel):
    filename: str
    total_size: int
    total_chunks: int
    user_id: str

CHUNK_SIZE = 6 * 1024 * 1024


@router.post("/upload/init")
def init_upload(request: InitUploadRequest):

    session_id = str(uuid.uuid4())
    cloudinary_upload_id = str(uuid.uuid4())

    data = {
        "id": session_id,
        "user_id": request.user_id,
        "filename": request.filename,
        "total_size": request.total_size,
        "total_chunks": request.total_chunks,
        "received_chunks": 0,
        "status": "uploading",
        "cloudinary_upload_id": cloudinary_upload_id,
    }

    response = supabase.table("upload_sessions").insert(data).execute()

    return {
        "message": "Upload initialized",
        "session_id": session_id,
        "cloudinary_upload_id": cloudinary_upload_id,
        "data": response.data
    }

@router.put("/upload/chunk/{session_id}")
async def upload_chunk(
    session_id: str,
    chunk_index: int,
    chunk: UploadFile = File(...)
):

# 1️⃣ Fetch upload session from Supabase
    session_response = (
        supabase
        .table("upload_sessions")
        .select("*")
        .eq("id", session_id)
        .execute()
    )

# 2️⃣ Check if session exists
    if not session_response.data:
        raise HTTPException(
            status_code=404,
            detail="Upload session not found"
        )

# 3️⃣ Extract database row
    session = session_response.data[0]


# 4️⃣ Get Cloudinary upload ID and total file size
    cloudinary_upload_id = session["cloudinary_upload_id"]
    total_size = session["total_size"]


# 5️⃣ Validate chunk index
    if chunk_index < 0 or chunk_index >= session["total_chunks"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid chunk index"
        )

# 6️⃣ Read chunk bytes
    data = await chunk.read()

    print("///////////////////////////////////////////////////////")
    print("Received chunk size:", len(data))
    print("Chunk index:", chunk_index)

# 7️⃣ Get actual chunk size 
    actual_chunk_size = len(data)

# 8️⃣ Calculate start byte 
    start_byte = chunk_index * CHUNK_SIZE

# 9️⃣ Calculate end byte 
    end_byte = start_byte + actual_chunk_size - 1

# 🔟 Build Content-Range header 
    content_range = f"bytes {start_byte}-{end_byte}/{total_size}"
    
    cloudinary_response = upload_chunk_to_cloudinary(
    data=data,
    content_range=content_range,
    cloudinary_upload_id=cloudinary_upload_id,
    )

    if cloudinary_response.get("done") is True:

        cloudinary_url = cloudinary_response.get("secure_url")

        if cloudinary_url:

            (
                supabase
                .table("upload_sessions")
                .update({
                    "cloudinary_url": cloudinary_url,
                    "status": "processing"
                })
                .eq("id", session_id)
                .execute()
            )

    chunk_respone = (
        supabase
        .table("upload_chunks")
        .upsert(
            {
                "session_id": session_id,
                "chunk_index": chunk_index
            },
            on_conflict="session_id,chunk_index"
        )
        .execute()
    )

    count_response = (
        supabase
        .table("upload_chunks")
        .select("id", count="exact")
        .eq("session_id", session_id)
        .execute()
    )

    received_chunks = count_response.count or 0

    # upload received_chunks count:
    (
        supabase
        .table("upload_sessions")
        .update({
            "received_chunks" : received_chunks
        })
        .eq("id", session_id)
        .execute()
    )

    return { 
        "message": "Chunk range calculated", 
        "session_id": session_id, 
        "chunk_index": chunk_index, 
        "chunk_size": actual_chunk_size, 
        "start_byte": start_byte, 
        "end_byte": end_byte, 
        "total_size": total_size, 
        "content_range": content_range, 
        "cloudinary_upload_id": cloudinary_upload_id,
        "cloudinary_response": cloudinary_response,
        }

@router.post("/upload/complete/{session_id}")
def complete_upload(session_id: str):

    session_response = (
        supabase
        .table("upload_sessions")
        .select("*")
        .eq("id", session_id)
        .execute()
    )

    if not session_response.data:
        raise HTTPException(
            status_code=404,
            detail="upload session not found"
        )

    session =  session_response.data[0]

    total_chunks = session["total_chunks"]
    received_chunks = session["received_chunks"]

    if received_chunks != total_chunks:
        raise HTTPException(
            status_code=400,
            details=
                {
                "message": "Not all chunks received",
                "received_chunks": received_chunks,
                "total_chunks": total_chunks
            }
        )

    cloudinary_url = session.get("cloudinary_url")

    if not cloudinary_url:
        raise HTTPException(
            status_code=400,
            detials="Cloudinary upload is not finalized yet"
        )

    # Mark upload as completed
    (
        supabase
        .table("upload_sessions")
        .update({ "status": "completed" })
        .eq("id", session_id)
        .execute()
    )

    return { 
        "message": "Upload completed successfully",
        "session_id": session_id,
        "status": "completed",
        "cloudinary_url": cloudinary_url 
    }