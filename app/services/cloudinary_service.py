import os
import time
import requests
import cloudinary
from cloudinary.utils import api_sign_request
from dotenv import load_dotenv

load_dotenv()

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True,
)


def upload_chunk_to_cloudinary(
    data: bytes,
    content_range: str,
    cloudinary_upload_id: str,
):
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
    api_key = os.getenv("CLOUDINARY_API_KEY")
    api_secret = os.getenv("CLOUDINARY_API_SECRET")

    url = f"https://api.cloudinary.com/v1_1/{cloud_name}/video/upload"

    timestamp = int(time.time())

    params_to_sign = {
        "timestamp": timestamp,
    }

    signature = api_sign_request(
        params_to_sign,
        api_secret,
    )

    headers = {
        "Content-Range": content_range,
        "X-Unique-Upload-Id": cloudinary_upload_id,
    }

    files = {
        "file": ("chunk", data),
    }

    data_fields = {
        "api_key": api_key,
        "timestamp": timestamp,
        "signature": signature,
    }

    print("Data bytes:", len(data))
    print("Content-Range:", content_range)
    print("Upload ID:", cloudinary_upload_id)

    response = requests.post(
        url,
        headers=headers,
        files=files,
        data=data_fields,
    )

    print("Cloudinary status:", response.status_code)
    print("Cloudinary response:", response.text)

    response.raise_for_status()

    return response.json()