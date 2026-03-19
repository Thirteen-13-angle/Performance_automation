from itertools import count
from locust import HttpUser, task, between, events
import random
import base64
import json
import time
from datetime import datetime, timedelta


device_registry = {}
LOCK_DURATION = timedelta(minutes=1)

@events.request.add_listener
def on_request(request_type, name, response_time, response_length, exception, **kw):
    print(f"[DEBUG] {request_type} {name} - {response_time}ms - Exception: {exception}")

class OSELLUser(HttpUser):
    wait_time = between(1, 3)
    start_number = random.randint(190000000, 199999999) * 100
    phone_counter = count(start_number) 
    used_phones = set()
    
    def get_unique_phone(self):
        return str(next(self.phone_counter))
    
    def get_device_fingerprint(self):
        if not hasattr(self, "_device_id"):
            self._device_id = f"TEST-DEVICE-{random.randint(10000000, 99999999)}"
        return self._device_id
    
    sample_header = "bGFuPWlkJmFwcF9uYW1lPW9zZWxsLmlkJmRldmljZV90eXBlPTEmZGV2aWNlX2lkPTk4NjY1NDY4LTIxZGItM2RkMS1iYjA0LTM0MGI5ODFkNzI3YyZ2ZXJzaW9uX2NvZGU9MzAyNSZ0aW1lX3pvbmU9OCZvcz1hbmRyb2lkLTI4JmRldmljZV9jb2RlPU9QUE8tUENSVDAwJm5ldD13aWZpJnZlcnNpb25fbmFtZT00LjE2LjAuYjM2MDUmdGltZXN0YW1wPTE3NDgzOTU1MDAwMTY="
    
    def on_start(self):
        self.phone = self.get_unique_phone() 
        self.area_code = "86"
        self.vercode = None
        self.token = None
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()
    
    def update_ecommerce_header(self):
        decoded = base64.b64decode(self.sample_header).decode('utf-8')
        parts = dict(p.split('=') for p in decoded.split('&'))
        parts["device_id"] = self.get_device_fingerprint()  
        parts["timestamp"] = str(int(time.time() * 1000))
        self.updated_header = base64.b64encode('&'.join(f"{k}={v}" for k,v in parts.items()).encode()).decode()
    
    @task
    def full_user_flow(self):
        # 1. 发送验证码
        if not self.send_verification_code():
            return          
        # 2. 获取用户协议
        if not self.get_articles_by_types():
            return       
        # 3. 注册用户
        if not self.register_user():
            return           
        # 4-12. 登录后操作流程
        self.execute_post_login_actions()
    
    def send_verification_code(self, max_retries=3):
        """发送验证码（带自动切换手机号和重试）"""
        for attempt in range(max_retries):
            payload = {
                "phone": self.phone,
                "area_code": self.area_code,
                "code_method": "sms",
                "code_operate": "1030",
                "_deviceTime_": self.device_time
            }
            
            with self.client.post(
                "/api/Public/SendCode",
                headers={
                    "Accept-Language": "in",
                    "EcommerceHeader": self.updated_header
                },
                json=payload,
                name = "/api/Public/SendCode",
                catch_response=True,
                name=f"/api/Public/SendCode (attempt {attempt+1})"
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
                            continue
                    except json.JSONDecodeError:
                        response.failure("Invalid JSON response")
                else:
                    response.failure(f"Status code: {response.status_code}")
            
            time.sleep(1)
        return False
    
    def get_articles_by_types(self):
        """获取用户协议/免责声明"""
        payload = {
            "types": ["disclaimer_product"],
            "version": 0,
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            "/api/Informationsallauth/GetArticlesByTypesList",
            headers={
                "Accept-Language": "in",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            name = "/api/Informationsallauth/GetArticlesByTypesList",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        response.success()
                        return True
                    response.failure(f"Get articles failed: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Status code: {response.status_code}")
        return False
    
    def handle_registered_number(self):
        """处理已注册号码"""
        print(f"手机号 {self.phone} 已注册，自动切换新号码")
        self.phone = self.get_unique_phone()
        self.update_ecommerce_header()
    
    def register_user(self, max_retries=3):
        """注册用户（带自动重试）"""
        for attempt in range(max_retries):
        # 检查设备注册锁
            current_device = self.get_device_fingerprint()
            last_reg_time = device_registry.get(current_device)
            if last_reg_time and datetime.now() - last_reg_time < LOCK_DURATION:
                wait_seconds = (LOCK_DURATION - (datetime.now() - last_reg_time)).total_seconds()
                print(f"等待设备冷却: {wait_seconds:.1f}秒")
                time.sleep(wait_seconds)
            payload = {
                "phone": self.phone,
                "phone_vercode": self.vercode,
                "password": "e10adc3949ba59abbe56e057f20f883e",
                "area_code": self.area_code,
                "source": "",
                "reg_type": "10",
                "is_agree_disclaimer_product": True,
                "_deviceTime_": self.device_time
            }
            
            with self.client.post(
                "/api/Users/AppRegisterUser",
                headers={
                    "Accept-Language": "in",
                    "EcommerceHeader": self.updated_header
                },
                json=payload,
                name = "/api/Users/AppRegisterUser",
                catch_response=True,
                name=f"/api/Users/AppRegisterUser (attempt {attempt+1})"
            ) as response:
                if response.status_code == 200:
                    try:
                        data = response.json()
                        if data.get("status_code") == 0:
                            self.token = data["result"]["token"]
                            device_registry[self.get_device_fingerprint()] = datetime.now()
                            response.success()
                            return True
                        elif data.get("status_code") == 205:
                            self.handle_registered_number()
                            if not self.send_verification_code():
                                return False
                            continue
                    except json.JSONDecodeError:
                        response.failure("Invalid JSON response")
                else:
                    response.failure(f"Status code: {response.status_code}")
            
            time.sleep(1)
        return False
    
    def execute_post_login_actions(self):
        actions = [
            self.user_login,
            self.get_member_info,
            self.get_homepage_config,
            self.get_product_rank,
            self.get_product_list,
            self.show_authentication_message,
            self.get_agentnopay_order,
            self.login_binding_userinterest,
            self.ad_activity
        ]
        
        for action in actions:
            if not action():
                break
    
    def user_login(self):
        login_payload = {
            "username": self.phone,
            "password": "e10adc3949ba59abbe56e057f20f883e",
            "area_code": self.area_code,
            "login_type": "2",
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            "/api/Users/AppUserLogin",
            headers={
                "Accept-Language": "in",
                "EcommerceHeader": self.updated_header
            },
            json=login_payload,
            name  ="/api/Users/AppUserLogin",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        self.token = data["result"]["token"]
                        response.success()
                    else:
                        response.failure(f"Login failed: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Status code: {response.status_code}")
    
    def get_member_info(self):
        with self.client.post(
            "/api/Users/GetMemberinfo",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json={"_deviceTime_": self.device_time},
            name = "/api/Users/GetMemberinfo",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        response.success()
                    else:
                        response.failure(f"Get member info failed: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Status code: {response.status_code}")

    def get_homepage_config(self):
        with self.client.post(
            "/api/AppManagement/GetAppHomePageConfiguration",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json={"_deviceTime_": self.device_time},
            name ="/api/AppManagement/GetAppHomePageConfiguration",
            catch_response=True
        ) as response:
            self.check_response(response, "Get homepage config")
    
    def get_product_rank(self):
        with self.client.post(
            "/api/AppManagement/ProductLibRank",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json={"_deviceTime_": self.device_time},
            name ="/api/AppManagement/ProductLibRank",
            catch_response=True
        ) as response:
            self.check_response(response, "Get product rank")
    
    def get_product_list(self):
        product_list_payload = {
            "page": 1,
            "size": 20,
            "_deviceTime_": self.device_time
        }
        with self.client.post(
            "/api/Products/ProductLibList",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=product_list_payload,
            name = "/api/Products/ProductLibList",
            catch_response=True
        ) as response:
            self.check_response(response, "Get product list")

    def show_authentication_message(self):
        with self.client.post(
            "/api/AppManagement/ShowAuthenticationMessage",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json={"_deviceTime_": self.device_time},
            name = "/api/AppManagement/ShowAuthenticationMessage",
            catch_response=True
        ) as response:
            self.check_response(response, "Show authentication message")

    def get_agentnopay_order(self):
        with self.client.post(
            "/api/AppOrder/GetAgentNoPayOrder",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json={"_deviceTime_": self.device_time},
            name = "/api/AppOrder/GetAgentNoPayOrder",
            catch_response=True
        ) as response:
            self.check_response(response, "Get agent no pay order")

    def login_binding_userinterest(self):
        binding_userinterest_payload = {
            "product_cates": ["59"],
            "_deviceTime_": self.device_time
        }
        with self.client.post(
            "/api/AppLoginPage/LoginBindingUserInterest",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=binding_userinterest_payload,
            name = "/api/AppLoginPage/LoginBindingUserInterest",
            catch_response=True
        ) as response:
            self.check_response(response, "Login binding userinterest")

    def ad_activity(self):
        ad_activity_payload = {
            "version_name": "4.16.0.b3605",
            "_deviceTime_": self.device_time
        }
        with self.client.post(
            "/api/AppManagement/AdActivity",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=ad_activity_payload,
            name = "/api/AppManagement/AdActivity",
            catch_response=True
        ) as response:
            self.check_response(response, "Ad activityt")
    
    def check_response(self, response, operation_name):
        """检查响应是否成功"""
        if response.status_code == 200:
            try:
                data = response.json()
                if data.get("status_code") == 0:
                    response.success()
                    return True
                response.failure(f"{operation_name} failed: {data}")
            except json.JSONDecodeError:
                response.failure(f"Invalid JSON response in {operation_name}")
        else:
            response.failure(f"{operation_name} status code: {response.status_code}")
        return False
    

#locust -f registration_process.py --host=https://service.sit.osell.com