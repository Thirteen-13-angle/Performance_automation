from locust import HttpUser, task, between
import random
import base64
import json
import time

# 加载用户凭证
def load_user_credentials():
    with open('user_credentials.json', 'r', encoding='utf-8') as f:
        return json.load(f)

USER_CREDENTIALS = load_user_credentials()

class OSELLShoppingUser(HttpUser):
    wait_time = between(1, 3)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
        self.client.timeout = 30
    
    def on_start(self):
        self.user_credential = random.choice(USER_CREDENTIALS)
        self.device_id = f"TEST-DEVICE-{random.randint(10000000, 99999999)}"

        # 登录获取token
        self.token = self.user_login()
        if not self.token:
            print(f'用户登录失败，跳过后续请求')
            return
            #self.environment.runner.quit()  # 如果登录失败，停止测试
    
    def update_ecommerce_header(self, device_time=None):
        if not device_time:
            device_time = str(int(time.time() * 1000))
        header_data = {
            "lan": "id",
            "app_name": "osell.id",
            "device_type": "1",
            "device_id": self.device_id,
            "version_code": "3040",
            "time_zone": "8",
            "os": "android-28",
            "device_code": "OPPO-PCRT00",
            "net": "wifi",
            "version_name": "4.21.0",
            "timestamp": device_time
        }
        return base64.b64encode('&'.join(f"{k}={v}" for k,v in header_data.items()).encode()).decode()
    
    def user_login(self):
        device_time = str(int(time.time() * 1000))
        ecommerce_header=self.update_ecommerce_header(device_time)
        payload = {
            #"username": "18725734005",
            "username":self.user_credential["username"],
            "password": "e10adc3949ba59abbe56e057f20f883e",
            "phone_vercode": "",
            "area_code": "86",
            "login_type": "2",
            "code_operate": "1010",
            "_deviceTime_": device_time
        }
        
        with self.client.post(
            "/api/Users/AppUserLogin",
            headers={
                "Accept-Language": "in",
                "EcommerceHeader": ecommerce_header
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
        
    def _get_auth_headers(self, device_time=None):
        if not device_time:
            device_time = str(int(time.time() * 1000))           
        headers = {
            "Accept-Language": "in",
            "EcommerceHeader": self.update_ecommerce_header(device_time)
        }       
        if hasattr(self, 'token') and self.token:
            headers["Authorization"] = f"Bearer {self.token}"            
        return headers, device_time
    
    def _make_request(self, endpoint, payload, operation_name):
        """通用的请求方法"""
        headers, device_time = self._get_auth_headers()       
        # 确保payload中的_deviceTime_与header一致
        payload["_deviceTime_"] = device_time
        with self.client.post(
            endpoint,
            headers=headers,
            json=payload,
            catch_response=True,
            timeout=15
        ) as response:
            self._check_response(response, operation_name)
    
    def _check_response(self, response, operation_name):
        """通用的响应检查方法"""
        if response.status_code == 200:
            try:
                data = response.json()
                if data.get("status_code") == 0 or data.get("code") == 200:
                    response.success()
                    return True
                response.failure(f"{operation_name} failed: {data}")
            except json.JSONDecodeError:
                response.failure(f"Invalid JSON response in {operation_name}")
        else:
            response.failure(f"{operation_name} status code: {response.status_code}")
        return False
    
    @task
    def home_productlsit1(self):
        if random.random() < 0.75:
            page = 1
        else:
            page = random.randint(2, 4)
        payload = {
            "page": page,
            "size": 20}
        self._make_request("/api/Products/ProductLibList", payload, "首页商品列表")


#locust -f homepage_product_list.py --host=https://service.sit.osell.com
#20251226首页商品列表性能测试脚本