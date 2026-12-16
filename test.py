import cloudinary
import cloudinary.uploader

result = cloudinary.uploader.upload(
    "https://res.cloudinary.com/demo/image/upload/sample.jpg"
)
print(result["secure_url"])