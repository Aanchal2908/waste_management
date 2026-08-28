# import requests

# with open("plastic.jpg", "rb") as image:
#     response = requests.post(
#         "http://127.0.0.1:5000/detect-waste",
#         files={"image": image}
#     )

# print("Status:", response.status_code)
# print("Result:")
# print(response.json())
import requests

print("Sending image to Flask...")

with open("plastic.jpg", "rb") as image:

    response = requests.post(
        "http://127.0.0.1:5000/detect-waste",
        files={"image": image},
        timeout=60
    )

print("Status:", response.status_code)
print("Result:")
print(response.json())