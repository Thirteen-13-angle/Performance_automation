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

class OSELLInquiryUser(HttpUser):
    wait_time = between(1, 3)
    
    test_product_category = "19879"
    test_product_name = "FASHION"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
    
    def on_start(self):
        self.user_credential = random.choice(USER_CREDENTIALS)
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()
        # 登录获取token
        self.token = self.user_login()
        if not self.token:
            self.environment.runner.quit()  # 如果登录失败，停止测试
        #询单ID
        self.inquiry_id =None
        
        # 地区信息
        self.country_id = None
        self.province_id = None
        self.city_id = None
        self.county_id = None
    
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
    def full_inquiry_flow(self):
        # 1. 获取扩展数据
        self.get_extend_data()
        
        # 2. 获取分类选项
        self.get_category_options()
        
        # 3. 查询询单商品品类的商品列表
        self.get_inquiry_product_list()
        
        # 获取地区信息
        self.get_regions()
        self.get_objectstorage_tokenwithexpire()
        
        #创建询单
        self.add_or_update_inquiry()
        
        #获取询单列表
        self.get_inquiry_list_for_member()

        #获取第一个询单的详情
        self.get_detail_inquiry()
    
    def get_extend_data(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/inquiry/getextenddata", payload, "Get extend data")
    
    def get_category_options(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/inquiry/getcategoryoptions", payload, "Get category options")

    def get_inquiry_product_list(self):
        payload = {
            "product_name": self.test_product_name,
            "product_category": self.test_product_category,
            "min_price": str(random.randint(1000, 5000)),
            "max_price": str(random.randint(10000, 20000)),
            "page": 1,
            "size": 20,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Products/InquiryProductList", payload, "Get inquiry product list") 
    
    def get_regions(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/Public/GetRegions", payload, "Get regions")

    def get_objectstorage_tokenwithexpire(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/Users/GetObjectStorageTokenWithExpire", payload, "Get object storage token with expire")
    
    def add_or_update_inquiry(self):        
        payload = {
            "product_category": int(self.test_product_category),
            "product_name": self.test_product_name,
            "product_num": random.randint(5, 20),
            "quoted_start_price": str(random.randint(1000, 5000)),
            "quoted_price": str(random.randint(10000, 20000)),
            "demand_describe": "DETAIL",
            "array_img": "https://obj.osell.com/osell/app_dev/20250528/image/4448169555017072640.png",
            "array_video": "",
            "end_time": "2026/06/04",
            "country": "7474",
            "province": "10252",
            "city": "12355",
            "county": "15305",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/inquiry/addorupdate", payload, "Add or update inquiry")
    
    def get_inquiry_list_for_member(self):
        payload = {
            "status": "",
            "product_name": "",
            "page": 1,
            "size": 20,
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            "/api/inquiry/getlistformember",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Get inquiry list for member"):
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        result = data.get("result", [])
                        if not result:
                            response.failure("Inquiry list is empty")
                            return False
                        first_inquiry = result[0]
                        self.inquiry_id = first_inquiry.get("inquiry_id")
                        if not self.inquiry_id:
                            response.failure("Missing inquiry_id in result")
                            return False
                        return True
                except Exception as e:
                    response.failure(f"Parse response failed: {str(e)}")
            return False
        
    def get_detail_inquiry(self):
        if not self.inquiry_id:
            return False
        payload = {
            "inquiry_id": self.inquiry_id,
            "_deviceTime_": self.device_time
            }
        self._make_request("/api/inquiry/getdetailsformember", payload, "Get details for member")
    

#locust -f inquiry_process.py --host=https://service.sit.osell.com