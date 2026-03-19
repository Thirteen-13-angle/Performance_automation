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

class OSELLCustomerServiceUser(HttpUser):
    wait_time = between(1, 3)
    
    test_business_id = "4243355321868746752"
    test_spu_id = "4387318898354028544"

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
        
        # 初始化聊天相关变量
        self.group_id = None
    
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
    def customer_service_flow(self):
        # 1. 获取VIP信息
        self.get_vip_info()
        
        # 2. 获取唯一聊天组
        if not self.get_unique_chat_group():
            return
            
        # 3. 获取推荐按钮
        self.get_recommend_buttons()
        
        # 4. 获取推荐问题列表
        self.get_recommend_questions()

        self.log_recommend_questions()

        self.get_message_list()

        self.get_chat_userlist()

        self.get_messagelist()
    
    def get_vip_info(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/Users/GetAppVipRaiList", payload, "Get VIP info")
    
    def get_unique_chat_group(self):
        payload = {
            "business_id": self.test_business_id,
            "group_type": 99,
            "_deviceTime_": self.device_time
        }        
        with self.client.post(
            "/api/Chat/GetUniqueChatGroup",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Get unique chat group"):
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        self.group_id = data.get("result", {}).get("group_id")
                        return True
                except Exception as e:
                    response.failure(f"Parse chat group response failed: {str(e)}")
            return False
    
    def get_recommend_buttons(self):
        if not self.group_id:
            return            
        payload = {
            "store_id": self.test_business_id,
            "group_id": self.group_id,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Chat/RecommendButtons", payload, "Get recommend buttons")
    
    def get_recommend_questions(self):
        if not self.group_id:
            return            
        payload = {
            "spu_id": self.test_spu_id,
            "group_id": self.group_id,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Chat/ListRecommendQuestions", payload, "List recommend questions")

    def log_recommend_questions(self):
        if not self.group_id:
            return            
        payload = {
            "spu_id": self.test_spu_id,
            "question_no": "IM_QUES_01",
            "chat_group_id": self.group_id,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Chat/LogRecommendQuestion", payload, "Log recommend questions")

    def get_message_list(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/Chat/PushMessageStatusList", payload, "Get Message Status List")

    def get_chat_userlist(self):           
        payload = {
            "keyword": "Global",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/chat/GetChatUserList", payload, "Get chat user list")

    def get_messagelist(self):           
        payload = {
            "page": 1,
            "size": 20,
            "category": "system",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Chat/PushMessageList", payload, "Get message list")
    

#locust -f chat_with_store_process.py --host=https://service.sit.osell.com