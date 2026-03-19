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

class OSELLCartUser(HttpUser):
    wait_time = between(1, 3)
    
    test_business_id = "4387318898354028544"
    test_sku_id = "4387318898798624768"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
    
    def on_start(self):
        # 从账号池中随机选择一个用户
        self.user_credential = random.choice(USER_CREDENTIALS)
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()
        
        # 登录获取token
        self.token = self.user_login()
        if not self.token:
            self.environment.runner.quit()  # 如果登录失败，停止测试
    
    def get_device_fingerprint(self):
        return f"TEST-DEVICE-{random.randint(10000000, 99999999)}"
    
    def update_ecommerce_header(self):
        device_id = self.get_device_fingerprint()
        header_data = {
            "lan": "id",
            "app_name": "osell.id",
            "device_type": "1",
            "device_id": device_id,
            "version_code": "3025",
            "time_zone": "8",
            "os": "android-28",
            "device_code": "OPPO-PCRT00",
            "net": "wifi",
            "version_name": "4.16.0.b3605",
            "timestamp": self.device_time
        }
        self.updated_header = base64.b64encode('&'.join(f"{k}={v}" for k,v in header_data.items()).encode()).decode()
    
    def user_login(self):
        payload = {
            "username": self.user_credential["username"],
            "password": "e10adc3949ba59abbe56e057f20f883e",
            "phone_vercode": "",
            "area_code": "86",
            "login_type": "2",
            "code_operate": "1010",
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            "/api/Users/AppUserLogin",
            headers={
                "Accept-Language": "in",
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
            "Accept-Language": "in",
            "Authorization": f"Bearer {self.token}",
            "EcommerceHeader": self.updated_header
        }
    
    def _make_request(self, endpoint, payload, operation_name):
        """通用的请求方法"""
        with self.client.post(
            endpoint,
            headers=self._get_auth_headers(),
            json=payload,
            catch_response=True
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
    def full_cart_flow(self):
        # 1. 收藏商品
        self.collect_product()        
        # 2. 批量加入购物车
        self.add_to_cart()        
        # 3. 获取购物车列表
        self.get_cart_list()
        # 4.选中或者取消选中购物车中商品
        self.check_cartbatch()
        # 5.更改购物车中商品数量
        self.update_cartbatch()        
        # 6. 从购物车移除商品
        self.remove_from_cart()
        # 7.收藏列表
        self.get_collect_productlist()
        #取消收藏
        self.cancel_the_collection()
    
    def collect_product(self):
        payload = {
            "business_id": self.test_business_id,
            "type": "10",
            "is_collect": True,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Users/MemberCollect", payload, "Collect product")
    
    def add_to_cart(self):
        payload = {
            "sku_list": [{
                "sku_id": self.test_sku_id,
                "sku_qty": 100,
                "is_checked": 1
            }],
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/appcart/AddCartBatch", payload, "Add to cart")
    
    def get_cart_list(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/appcart/GetCartList", payload, "Get cart list")

    def check_cartbatch(self):
        payload = {
            "sku_list": [{
                "sku_id": self.test_sku_id,
                "sku_qty": 100,
                "is_checked": 0
            }],
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/appcart/CheckCartBatch", payload, "Check cart batch")

    def update_cartbatch(self):
        payload = {
            "sku_list": [{
                "sku_id": self.test_sku_id,
                "sku_qty": 200,
                "is_checked": 1
            }],
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/appcart/UpdateCartBatch", payload, "Update cart batch")
    
    def remove_from_cart(self):        
        payload = {
              "sku_list": [
                {
                "sku_id": self.test_sku_id,
                "sku_qty": 0
                }
            ],
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/appcart/RemoveCartBatch", payload, "Remove from cart")

    def get_collect_productlist(self):
        payload = {
            "name": "",
            "page": 1,
            "size": 20, 
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Products/GetCollectProductList", payload, "Get collect product list")

    def cancel_the_collection(self):
        payload = {
            "business_id": self.test_business_id,
            "type": "10",
            "is_collect": False,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Users/MemberCollect", payload, "Cancel the collection")

    
#locust -f collecting_shoppingcart_process.py --host=https://service.sit.osell.com