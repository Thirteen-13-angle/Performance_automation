from locust import HttpUser, task, between
import json
import random
import base64
import time
from datetime import datetime


# 加载用户凭证
def load_user_credentials():
    with open('user_credentials.json', 'r', encoding='utf-8') as f:
        return json.load(f)

USER_CREDENTIALS = load_user_credentials()

class OSELLCouponUser(HttpUser):
    wait_time = between(1, 3)

    product_id = "4387318898354028544"
    store_id = "4243355321868746752"
    coupon_codes = ["COPL01060525413","COPL01060525575","COPL01060525325","COPL01060525293","COPL01060525184"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
        self.available_coupons = []  # 存储当前用户可用的优惠券列表
        self.current_coupon_id = None  # 当前使用的优惠券ID

    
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
        
    def switch_user(self):
        """切换用户"""
        # 记录当前用户索引
        current_index = USER_CREDENTIALS.index(self.user_credential)
        # 选择下一个用户(循环)
        next_index = (current_index + 1) % len(USER_CREDENTIALS)
        self.user_credential = USER_CREDENTIALS[next_index]        
        # 重新登录
        self.token = self.user_login()
        if not self.token:
            self.environment.runner.quit()
    
    @task(3)
    def product_lib_detail(self):
        """商品详情接口"""
        payload = {
            "product_id": self.product_id,
            "type": 2,
            "fr": "shop",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Products/ProductLibDetail", payload, "Product detail")
    
    @task(2)
    def get_can_receive_coupon_list(self):
        """店铺可领取优惠券列表接口"""
        payload = {
            "store_id": self.store_id,
            "product_id": self.product_id,
            "is_groupbuy": False,
            "_deviceTime_": self.device_time
        }
        with self.client.post(
            "/api/AppCoupon/GetCanReceiveCouponList",
            headers={
                "Accept-Language": "in",
                "EcommerceHeader": self.updated_header,
                "Authorization": f"Bearer {self.token}"
            },
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        response.success()
                        # 更新可用优惠券列表
                        self.available_coupons = [coupon["coupon_main_id"] for coupon in data.get("result", [])]
                        if not self.available_coupons:
                            # 如果没有可用优惠券，切换用户
                            self.switch_user()
                            response.failure("No available coupons, switching user")
                    else:
                        response.failure(f"Get coupon list failed: {data}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Get coupon list status code: {response.status_code}")
    
    @task(1)
    def one_click_receive_coupon(self):
        """领取店铺优惠券接口"""
        if not self.available_coupons:
            # 如果没有可用优惠券，先获取
            self.get_can_receive_coupon_list()
            if not self.available_coupons:
                return  # 仍然没有则跳过        
        # 随机选择一个优惠券
        self.current_coupon_id = random.choice(self.available_coupons)        
        payload = {
            "coupon_main_id": self.current_coupon_id,
            "_deviceTime_": self.device_time
        }        
        with self.client.post(
            "/api/AppCoupon/OneClickReceiveCoupon",
            headers={
                "Accept-Language": "in",
                "EcommerceHeader": self.updated_header,
                "Authorization": f"Bearer {self.token}"
            },
            json=payload,
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        response.success()
                        # 领取成功后从可用列表中移除
                        self.available_coupons.remove(self.current_coupon_id)
                    else:
                        response.failure(f"Receive coupon failed: {data}")
                        # 如果领取失败(如已领取过)，从可用列表中移除
                        if self.current_coupon_id in self.available_coupons:
                            self.available_coupons.remove(self.current_coupon_id)
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Receive coupon status code: {response.status_code}")
    
    @task(2)
    def get_app_coupon_list(self):
        """用户优惠券列表接口"""
        payload = {
            "coupon_status": 1,
            "page": 1,
            "size": 20,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppCoupon/GetAppCouponList", payload, "Get app coupon list")

    @task(2)    
    def user_receive_coupon(self):
        """用户领取平台优惠券接口（优化版）"""
        # 使用实例变量避免修改类变量
        if not hasattr(self, 'available_coupon_codes'):
            self.available_coupon_codes = self.coupon_codes.copy()        
        max_attempts = len(self.available_coupon_codes)
        last_error = None        
        for attempt in range(max_attempts):
            if not self.available_coupon_codes:
                break                
            coupon_code = random.choice(self.available_coupon_codes)
            payload = {
                "coupon_code": coupon_code,
                "coupon_main_id": coupon_code,
                "_deviceTime_": self.device_time
            }            
            try:
                with self.client.post(
                    "/api/AppCoupon/UserReceiveCoupon",
                    headers=self._get_auth_headers(),
                    json=payload,
                    catch_response=True
                ) as response:
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            if data.get("status_code") == 0:
                                response.success()
                                return True
                            elif data.get("status_code") == 5:
                                self.available_coupon_codes.remove(coupon_code)
                                last_error = f"Coupon {coupon_code} already received"
                                continue
                            else:
                                last_error = f"Receive failed: {data}"
                                response.failure(last_error)
                        except json.JSONDecodeError:
                            last_error = "Invalid JSON response"
                            response.failure(last_error)
                    else:
                        last_error = f"HTTP {response.status_code}"
                        response.failure(last_error)
            except Exception as e:
                last_error = f"Request failed: {str(e)}"
                continue
        if last_error:
            with self.client.catch_response() as response:
                response.failure(f"All attempts failed. Last error: {last_error}")
        if not self.available_coupon_codes:
            self.switch_user()        
        return False
    
    @task(1)
    def shop_info(self):
        """从优惠券跳转店铺信息接口"""
        payload = {
            "sid": self.store_id,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Shop/ShopInfo", payload, "Shop info")
    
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
    
#locust -f coupon_process.py --host=https://service.sit.osell.com