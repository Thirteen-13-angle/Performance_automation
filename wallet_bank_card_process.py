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

class OSELLWalletUser(HttpUser):
    wait_time = between(1, 3)
    
    test_bank_id = "1"
    test_card_no = "578"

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
    def wallet_and_card_flow(self):
        self.list_cards()        
        self.list_banks()       
        self.add_card()       
        self.list_wallets()       
        self.get_balance()
    
    def list_cards(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/AppWithDrawal/ListCard", payload, "List cards")
    
    def list_banks(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/AppWithDrawal/ListBank", payload, "List banks")
    
    def add_card(self):
        card_suffix = str(random.randint(1000000, 9999999))
        payload = {
            "bank_card_name": self.user_credential["username"],
            "bank_card_no": f"{self.test_card_no}{card_suffix}",
            "bank_id": self.test_bank_id,
            "enum_banks_type_code": 0,
            "img_identity_card": "https://obj.osell.com/osell/app_dev/20250529/image/4448514034332860416.png",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppWithDrawal/AddCard", payload, "Add card")
    
    def list_wallets(self):
        payload = {
            "page": 1,
            "size": 50,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppWithDrawal/ListWallet", payload, "List wallets")
    
    def get_balance(self):
        payload={"_deviceTime_":self.device_time}
        self._make_request("/api/AppWithDrawal/GetBalance", payload, "Get balance")
    

#locust -f wallet_bank_card_process.py --host=https://service.sit.osell.com