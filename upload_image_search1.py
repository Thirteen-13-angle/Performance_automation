from locust import HttpUser, task, between
import random
import base64
import json
import time
import os


# 加载用户凭证
def load_user_credentials():
    with open('user_credentials.json', 'r', encoding='utf-8') as f:
        return json.load(f)

USER_CREDENTIALS = load_user_credentials()

class OSELLShoppingUser(HttpUser):
    wait_time = between(2, 5)  # 增加等待时间

    # 定义不同的服务地址
    SERVICE_HOST = "https://service.osell.com"
    UPLOAD_HOST = "https://upload.obj.osell.com"

    # 上传服务的固定token（从抓包获取）
    UPLOAD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJBUFBfSUQiOiI1IiwiQVBQX0tFWSI6ImFwcF9wcmQiLCJBUFBfUk9MRSI6ImZvcmV2ZXIiLCJ1bmlxdWVfbmFtZSI6ImFwcF9wcmQiLCJuYmYiOjE3NjExODgzNzQsImV4cCI6MTc2MTI3NDc3NCwiaWF0IjoxNzYxMTg4Mzc0LCJpc3MiOiJvc2VsbGZpbGUiLCJhdWQiOiJvc2VsbGZpbGUifQ.cxbDX0KvZoJWT7p8fqr_9GvBJjzUVMh1i1lYiIvDh0I"

    # 多个本地图片文件路径
    LOCAL_IMAGE_PATHS = [
        r"E:\大龙网\产品图片视频\瓶子B.png",
        r"E:\大龙网\产品图片视频\瓶子B4.png",
        r"E:\大龙网\产品图片视频\瓶子.png",
        r"E:\大龙网\产品图片视频\询单4.jpg",
        r"E:\大龙网\产品图片视频\询单3.jpg",
        r"E:\大龙网\产品图片视频\询单2.jpg",
        r"E:\大龙网\产品图片视频\询单1.jpg"
        # 添加更多图片路径...
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
        # 预加载所有图片数据
        self.images_data = self._load_all_images_data()
        # 添加小图片版本，用于降低搜索服务压力
        self.small_images_data = self._create_small_images()
    
    def _load_all_images_data(self):
        """预加载所有图片数据到内存"""
        images_data = {}
        for image_path in self.LOCAL_IMAGE_PATHS:
            try:
                if os.path.exists(image_path):
                    with open(image_path, 'rb') as f:
                        images_data[image_path] = f.read()
                    print(f"Loaded image: {image_path}, size: {len(images_data[image_path])} bytes")
                else:
                    print(f"警告：图片文件不存在: {image_path}")
            except Exception as e:
                print(f"加载图片文件失败 {image_path}: {e}")
        
        # 如果没有成功加载任何图片，使用默认图片
        if not images_data:
            print("使用默认测试图片")
            images_data['default'] = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
            )
        
        return images_data

    def _create_small_images(self):
        """创建小尺寸图片，降低搜索服务压力"""
        small_images = {}
        for image_path, image_data in self.images_data.items():
            try:
                # 如果图片太大，创建缩略图版本
                if len(image_data) > 50000:  # 大于50KB的图片
                    from PIL import Image
                    import io
                    
                    img = Image.open(io.BytesIO(image_data))
                    # 缩小图片尺寸
                    img.thumbnail((300, 300))
                    img_byte_arr = io.BytesIO()
                    img.save(img_byte_arr, format='JPEG', quality=70)
                    small_images[image_path] = img_byte_arr.getvalue()
                    print(f"Created small version: {len(small_images[image_path])} bytes")
                else:
                    small_images[image_path] = image_data
            except Exception as e:
                print(f"创建小图片失败 {image_path}: {e}")
                small_images[image_path] = image_data
        
        return small_images

    def on_start(self):
        self.user_credential = random.choice(USER_CREDENTIALS)
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()

        # 登录获取API服务的用户token
        self.token = self.user_login()
        if not self.token:
            self.environment.runner.quit()
    
    def get_device_fingerprint(self):
        return f"TEST-DEVICE-{random.randint(10000000, 99999999)}"
    
    def update_ecommerce_header(self):
        device_id = self.get_device_fingerprint()
        header_data = {
            "lan": "id",
            "app_name": "osell.id",
            "device_type": "1",
            "device_id": device_id,
            "version_code": "3039",
            "time_zone": "7",
            "os": "android-31",
            "device_code": "samsung-SM-A135F",
            "net": "wifi",
            "version_name": "4.20.2",
            "timestamp": self.device_time
        }
        self.updated_header = base64.b64encode('&'.join(f"{k}={v}" for k,v in header_data.items()).encode()).decode()
    
    def user_login(self):
        payload = {
            "username": "18725731001",
            "password": "e10adc3949ba59abbe56e057f20f883e",
            "phone_vercode": "",
            "area_code": "86",
            "login_type": "2",
            "code_operate": "1010",
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            f"{self.SERVICE_HOST}/api/Users/AppUserLogin",
            headers={
                "Accept-Language": "id",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        response.success()
                        return data["result"]["token"]
                    else:
                        response.failure(f"Login failed: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Login status code: {response.status_code}")
            return None
        
    def _get_auth_headers(self):
        """获取带认证的headers"""
        return {
            "Accept-Language": "id",
            "Authorization": f"Bearer {self.token}",
            "EcommerceHeader": self.updated_header
        }
    
    def _make_product_search_request(self, payload, retry_count=0):
        """专门处理产品搜索请求的方法，支持重试"""
        max_retries = 2
        
        with self.client.post(
            f"{self.SERVICE_HOST}/api/Products/ProductLibList",
            headers=self._get_auth_headers(),
            json=payload,
            catch_response=True,
            name="/api/Products/ProductLibList",
            timeout=30  # 增加超时时间
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0 or data.get("code") == 200:
                        response.success()
                        print(f"Product search success")
                        return True
                    else:
                        # 如果是网络或服务问题，尝试重试
                        if retry_count < max_retries:
                            wait_time = (retry_count + 1) * 2  # 指数退避
                            print(f"Search failed, retrying in {wait_time}s... (Attempt {retry_count + 1})")
                            time.sleep(wait_time)
                            return self._make_product_search_request(payload, retry_count + 1)
                        else:
                            response.failure(f"Product search failed after {max_retries} retries: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response in product search")
            else:
                # 如果是5xx错误，尝试重试
                if 500 <= response.status_code < 600 and retry_count < max_retries:
                    wait_time = (retry_count + 1) * 2
                    print(f"Server error {response.status_code}, retrying in {wait_time}s... (Attempt {retry_count + 1})")
                    time.sleep(wait_time)
                    return self._make_product_search_request(payload, retry_count + 1)
                else:
                    response.failure(f"Product search status code: {response.status_code}")
            return False

    def _upload_test_image(self, use_small_image=True):
        """上传本地图片文件"""
        try:
            if not self.images_data:
                response.failure("No image data available")
                return None
            
            # 随机选择一个图片
            image_path = random.choice(list(self.images_data.keys()))
            
            # 选择使用小图片还是原图
            if use_small_image and image_path in self.small_images_data:
                image_data = self.small_images_data[image_path]
                print("Using small image version")
            else:
                image_data = self.images_data[image_path]
            
            filename = os.path.basename(image_path)
            
            # 根据文件扩展名确定content_type
            file_ext = os.path.splitext(filename)[1].lower()
            content_type_map = {
                '.png': 'image/png',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.gif': 'image/gif',
                '.bmp': 'image/bmp',
                '.webp': 'image/webp'
            }
            content_type = content_type_map.get(file_ext, 'image/png')
            
            files = {
                'file': (filename, image_data, content_type)
            }
            
            print(f"Uploading file: {filename}, size: {len(image_data)} bytes")
            
            with self.client.post(
                f"{self.UPLOAD_HOST}/UploadNow/NowUploading?type=10000",
                headers={
                    "Accept-Language": "id",
                    "Authorization": f"Bearer {self.UPLOAD_TOKEN}"
                },
                files=files,
                name="/UploadNow/NowUploading",
                timeout=30  # 增加上传超时时间
            ) as response:
                if response.status_code == 200:
                    try:
                        data = response.json()
                        if data.get("code") == "000000" and data.get("result"):
                            image_url = data["result"][0]["meta"]
                            print(f"Upload success: {image_url}")
                            response.success()
                            return image_url
                        else:
                            response.failure(f"Upload failed: {data}")
                    except json.JSONDecodeError:
                        response.failure("Invalid JSON response in upload")
                else:
                    response.failure(f"Upload status code: {response.status_code}")
        except Exception as e:
            print(f"Upload exception: {str(e)}")
            response.failure(f"Upload exception: {str(e)}")
        return None
    
    @task(2)
    def image_search_workflow(self):
        """完整的图片搜索流程：先上传图片，然后用上传的图片搜索"""
        print("=== Starting Image Search Workflow ===")
        
        # 1. 上传图片（使用小图片降低压力）
        uploaded_image_url = self._upload_test_image(use_small_image=True)
        
        if uploaded_image_url:
            print(f"Using uploaded image for search: {uploaded_image_url}")
            # 2. 使用上传的图片进行搜索
            payload = {            
                "search_img_url": uploaded_image_url,
                "orderby": "moren",
                "page": 1,
                "size": 10,  # 减少返回结果数量
                "_deviceTime_": self.device_time
            }
            self._make_product_search_request(payload)
        else:
            print("Image upload failed, skipping search")
    
    @task(1)
    def upload_only(self):
        """单独测试图片上传接口"""
        self._upload_test_image(use_small_image=True)

    @task(1)
    def direct_product_search_with_small_image(self):
        """直接使用小图片URL进行搜索"""
        # 使用一些已知的小图片URL进行搜索
        small_image_urls = [
            "https://obj.osell.com/osell/app_prd/20251013/image/4498298710865739776.jpg",
            # 可以添加更多已知的小图片URL
        ]
        
        if small_image_urls:
            payload = {            
                "search_img_url": random.choice(small_image_urls),
                "orderby": "moren",
                "page": 1,
                "size": 10,
                "_deviceTime_": self.device_time
            }
            self._make_product_search_request(payload)


#locust -f upload_image_search1.py --host=https://service.osell.com