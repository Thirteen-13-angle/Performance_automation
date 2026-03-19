from itertools import count
from locust import HttpUser, task, between, events
import random
import base64
import json
import time
from datetime import datetime, timedelta

# 禁用设备冷却锁（测试时不需要）
# device_registry = {} 
# LOCK_DURATION = timedelta(minutes=1)

@events.request.add_listener
def on_request(request_type, name, response_time, response_length, exception, **kw):
    print(f"[DEBUG] {request_type} {name} - {response_time}ms - Exception: {exception}")

class OSELLUser(HttpUser):
    wait_time = between(2, 5)
    start_number = random.randint(190000000, 199999999) * 100
    phone_counter = count(start_number) 
    
    def get_unique_phone(self):
        return str(next(self.phone_counter))
    
    def handle_registered_number(self):
        print(f"[RETRY] Phone {self.phone} registered, switching number")
        self.phone = self.get_unique_phone()
        return True
    
    def get_device_fingerprint(self):
        return f"TEST-DEVICE-{random.randint(10000000, 99999999)}"
    
    def on_start(self):
        """初始化用户数据"""
        self.phone = self.get_unique_phone() 
        self.area_code = "86"
        self.vercode = None
        self.vercode2 = None
        self.token = None
        self.device_time = str(int(time.time() * 1000))
        self._update_headers()
    
    def _update_headers(self):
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
        self.ecommerce_header = base64.b64encode(
            '&'.join(f"{k}={v}" for k,v in header_data.items()).encode()
        ).decode()
        
        self.headers = {
            "Accept-Language": "in",
            "EcommerceHeader": self.ecommerce_header
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    @task(10)
    def full_user_flow(self):
        """完整用户流程（主测试场景）"""
        self._execute_steps([
            self.send_verification_code,
            self.get_articles_by_types,
            self.register_user,
            self.user_login,
            self.get_member_info,
            self.get_homepage_config,
            self.get_product_rank,
            self.get_product_list,
            self.show_authentication_message,
            self.get_countries,
            self.get_agentnopay_order,
            self.login_binding_userinterest,
            self.ad_activity
        ])

    @task(1)
    def login_only_flow(self):
        self._execute_steps([
            self.user_login,
            self.get_member_info
        ])

    def _execute_steps(self, steps):
        """执行步骤序列"""
        for step in steps:
            if not step():
                print(f"[WARN] Step {step.__name__} failed, breaking flow")
                break

    def send_verification_code(self):
        with self.client.post(
            "/api/Public/SendCode",
            headers=self.headers,
            json={
                "phone": self.phone,
                "area_code": self.area_code,
                "code_method": "sms",
                "code_operate": "1030",
                "_deviceTime_": self.device_time
            },
            name="/api/Public/SendCode",
            catch_response=True
        ) as response:
                if response.status_code == 200:
                    try:
                        data = response.json()
                        if data.get("status_code") == 0:
                            self.vercode = str(data["result"]["phone_vercode"])
                            response.success()
                            return True
                        elif data.get("status_code") == 205:
                            self.handle_registered_number()
                    except json.JSONDecodeError:
                        response.failure("Invalid JSON response")
                else:
                    response.failure(f"Status code: {response.status_code}")
        return False

    def get_articles_by_types(self):
        with self.client.post(
            "/api/Informationsallauth/GetArticlesByTypesList",
            headers=self.headers,
            json={
                "types": ["disclaimer_product"],
                "version": 0,
                "_deviceTime_": self.device_time
            },
            name="/api/Informationsallauth/GetArticlesByTypesList",
            catch_response=True
        ) as response:
            return self._check_response(response)

    def register_user(self):
        with self.client.post(
            "/api/Users/AppRegisterUser",
            headers=self.headers,
            json={
                "phone": self.phone,
                "phone_vercode": self.vercode,
                "password": "e10adc3949ba59abbe56e057f20f883e",
                "area_code": self.area_code,
                "source": "",
                "reg_type": "10",
                "is_agree_disclaimer_product": True,
                "_deviceTime_": self.device_time
            },
            name="/api/Users/AppRegisterUser",
            catch_response=True
        ) as response:
            if self._check_response(response):
                self.token = response.json().get("result", {}).get("token")
                self._update_headers()
                time.sleep(1)
                return True
            return False

    def user_login(self):
        with self.client.post(
            "/api/Users/AppUserLogin",
            headers=self.headers,
            json={
                "username": self.phone,
                "password": "e10adc3949ba59abbe56e057f20f883e",
                "area_code": self.area_code,
                "login_type": "2",
                "_deviceTime_": self.device_time
            },
            name="/api/Users/AppUserLogin",
            catch_response=True
        ) as response:
            if self._check_response(response):
                self.token = response.json().get("result", {}).get("token")
                self._update_headers()
                return True
            return False

    def get_member_info(self):
        with self.client.post(
            "/api/Users/GetMemberinfo",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name="/api/Users/GetMemberinfo",
            catch_response=True
        ) as response:
            return self._check_response(response)

    def get_homepage_config(self):
        with self.client.post(
            "/api/AppManagement/GetAppHomePageConfiguration",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name="/api/AppManagement/GetAppHomePageConfiguration",
            catch_response=True
        ) as response:
            return self._check_response(response)
        
    def get_product_rank(self):
        with self.client.post(
            "/api/AppManagement/ProductLibRank",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name ="/api/AppManagement/ProductLibRank",
            catch_response=True
        ) as response:
            return self._check_response(response)

    def get_product_list(self):
        with self.client.post(
            "/api/Products/ProductLibList",
            headers=self.headers,
            json={
                "page": 1,
                "size": 20,
                "_deviceTime_": self.device_time
            },
            name="/api/Products/ProductLibList",
            catch_response=True
        ) as response:
            return self._check_response(response)

    def show_authentication_message(self):
        with self.client.post(
            "/api/AppManagement/ShowAuthenticationMessage",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name="api/AppManagement/ShowAuthenticationMessage",
            catch_response=True
        ) as response:
            return self._check_response(response)
        
    def get_countries(self):
        with self.client.post(
            "/api/AppManagement/GetCountries",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name="/api/AppManagement/GetCountries",
            catch_response=True
        ) as response:
            return self._check_response(response)
        
    def get_agentnopay_order(self):
        with self.client.post(
            "/api/AppOrder/GetAgentNoPayOrder",
            headers=self.headers,
            json={"_deviceTime_": self.device_time},
            name = "/api/AppOrder/GetAgentNoPayOrder",
            catch_response=True
        ) as response:
            self._check_response(response)

    def login_binding_userinterest(self):
        with self.client.post(
            "/api/AppLoginPage/LoginBindingUserInterest",
            headers=self.headers,
            json={
            "product_cates": ["59"],
            "_deviceTime_": self.device_time
        },
            name = "/api/AppLoginPage/LoginBindingUserInterest",
            catch_response=True
        ) as response:
            self._check_response(response)

    def ad_activity(self):
        with self.client.post(
            "/api/AppManagement/AdActivity",
            headers=self.headers,
            json={
            "version_name": "4.16.0.b3605",
            "_deviceTime_": self.device_time
        },
            name = "/api/AppManagement/AdActivity",
            catch_response=True
        ) as response:
            self._check_response(response)

    def _check_response(self, response):
        """统一响应检查"""
        if response.status_code != 200:
            response.failure(f"HTTP {response.status_code}")
            return False
        
        try:
            data = response.json()
            if data.get("status_code") == 0:
                return True
            response.failure(f"API Error: {data.get('message')}")
            return False
        except json.JSONDecodeError:
            response.failure("Invalid JSON")
            return False
        
#locust -f registration_process1.py --host=https://service.sit.osell.com