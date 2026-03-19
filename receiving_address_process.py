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

class OSELLAddressUser(HttpUser):
    wait_time = between(1, 3)
    
    test_country_id = 7474
    test_province_id = 10252
    test_city_id = 12355
    test_county_id = 15305

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
    
    def on_start(self):
        self.user_credential = random.choice(USER_CREDENTIALS)
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()
        self.token = self.user_login()
        if not self.token:
            self.environment.runner.quit()  # 如果登录失败，停止测试
        
        # 初始化地址相关变量
        self.address_id = None
    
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
    def full_address_flow(self):
        # 1. 获取用户地址列表
        self.get_user_address_list()
        
        # 2. 获取地区信息
        self.get_regions()
        
        # 3. 添加用户地址
        self.add_user_address()
        
        # 只有成功添加地址才继续后续操作
        if self.address_id:
            # 4. 编辑用户地址
            self.edit_user_address()
            
            # 5. 删除用户地址
            self.delete_user_address()
    
    def get_user_address_list(self):
        payload = {
            "member_id": 0,
            "bd_id": 0,
            "source": 0,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/UserAddress/GetUserAddressList", payload, "Get user address list")
    
    def get_regions(self):
        payload={"_deviceTime_":self.device_time}
        self._make_request("/api/Public/GetRegions", payload, "Get regions")
    
    def add_user_address(self):
        phone_suffix = str(random.randint(0000, 99999))
        payload = {
            "address_id": 0,
            "country_id": self.test_country_id,
            "province_id": self.test_province_id,
            "city_id": self.test_city_id,
            "county_id": self.test_county_id,
            "address": f"Test Address {random.randint(1, 10000)}",
            "receiver_name": f"Test User {random.randint(1, 10000)}",
            "receiver_phone": f"1872573{phone_suffix}",
            "is_default": False,
            "member_id": 0,
            "_deviceTime_": self.device_time
        }           
        with self.client.post(
            "/api/UserAddress/AddUserAddress",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Add user address"):
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        self.address_id = data["result"]["address_id"]
                except Exception as e:
                    response.failure(f"Parse add address response failed: {str(e)}")
    
    def edit_user_address(self):
        if not self.address_id:
            return            
        payload = {
            "address_id": self.address_id,
            "country_id": self.test_country_id,
            "province_id": self.test_province_id,
            "city_id": self.test_city_id,
            "county_id": self.test_county_id,
            "address": f"Updated Address {random.randint(1, 10000)}",
            "receiver_name": f"Updated User {random.randint(1, 10000)}",
            "receiver_phone": f"1872573{random.randint(0000, 9999)}",
            "is_default": True,
            "member_id": 0,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/UserAddress/EditUserAddress", payload, "Edit user address")        
    
    def delete_user_address(self):
        if not self.address_id:
            return            
        payload = {
            "address_id": self.address_id,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/UserAddress/DelUserAddress", payload, "Delete user address")
        self.address_id = None

    
#locust -f receiving_address_process.py --host=https://service.sit.osell.com