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
    
    test_product_id = "4387318898354028544"
    test_sku_id = "4387318898798624768"
    test_store_id = "4243355321868746752"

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

        self.merge_sn = None
        self.order_id = None
        self.merge_payid = None
        self.payrecord_id = None
        self.commission_fee = None
    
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
    def full_shopping_flow(self):
        # 1. 查看商品详情
        self.view_product_detail()
        
        # 2. 获取可领取优惠券
        self.get_available_coupons()
        
        # 3. 结算商品
        self.checkout_products()
        
        # 4. 创建订单
        if not self.create_order():
            return
        
        # 5. 获取支付方式
        if not self.get_payment_methods():
            return
        
        # 6. 获取支付URL
        if not self.get_payment_url():
            return
        
        # 7. 获取存储token
        self.get_storage_token()
        
        # 8. 模拟银行支付
        if not self.mock_bank_payment():
            return
        
        # 9. 查看订单详情
        if not self.view_order_detail():
            return
        
        self.get_order_appstatus()

        self.get_order_listpage()

    
    def view_product_detail(self):
        payload = {
            "product_id": self.test_product_id,
            "type": 2,
            "fr": "shop",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Products/ProductLibDetail", payload, "View product detail")
    
    def get_available_coupons(self):
        payload = {
            "store_id": self.test_store_id,
            "product_id": self.test_product_id,
            "is_groupbuy": False,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppCoupon/GetCanReceiveCouponList", payload, "Get available coupons")
    
    def checkout_products(self):
        payload = {
            "data": "eyJhIjoiMzc5NzYwMyIsImIiOiIzNzk3NjAzIiwiYyI6MjB9", 
            "sku_list": [{
                "is_checked": 1,
                "sku_id": self.test_sku_id,
                "sku_qty": 100
            }],
            "check_from": 20,
            "nodes": [{
                "coupon": [],
                "fbo": "4268107212611649541",
                "fbo_coupon": [],
                "is_pickup": 1,
                "node_id": 1,
                "ship": "",
                "ship_coupon": [],
                "sku_list": [{
                    "is_checked": 1,
                    "sku_id": self.test_sku_id,
                    "sku_qty": 100
                }]
            }],
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/appcart/Checkout", payload, "Checkout products")
    
    def create_order(self):
        payload = {
            "data": "eyJhIjoiMzc5NzYwMyIsImIiOiIzNzk3NjAzIiwiYyI6MjB9", 
            "sku_list": [{
                "is_checked": 1,
                "sku_id": self.test_sku_id,
                "sku_qty": 100
            }],
            "check_from": 20,
            "nodes": [{
                "coupon": [],
                "fbo": "4268107212611649541",
                "fbo_coupon": [],
                "is_pickup": 1,
                "node_id": 1,
                "ship": "",
                "ship_coupon": [],
                "sku_list": [{
                    "is_checked": 1,
                    "sku_id": self.test_sku_id,
                    "sku_qty": 100
                }]
            }],
            "ignore_check": True,
            "_deviceTime_": self.device_time
        }        
        with self.client.post(
            "/api/appcart/CreateOrder",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Create order"):
                try:
                    data = response.json()
                    print(f"创建订单: merge_sn={data.get('result',{}).get('order_ids')}")
                    if data.get("status_code") == 0:
                        result = data.get("result", {})
                        self.merge_sn = result.get("merge_sn")
                        raw_order_id = result.get("order_ids", [""])[0]
                        self.order_id = f"SA{raw_order_id}" if raw_order_id else "" 
                        return True
                except Exception as e:
                    response.failure(f"Parse create order response failed: {str(e)}")
            return False
    
    def get_payment_methods(self):
        if not self.merge_sn:
            print("无法获取支付方式: merge_sn为空")
            return False            
        payload = {
            "merge_sn": self.merge_sn,
            "_deviceTime_": self.device_time
        }        
        with self.client.post(
            "/api/AppPay/GetAppOrderPayments",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Get payment methods"):
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        result = data.get("result", {})
                        self.merge_payid = result.get("merge_payid")
                        payment_infos = result.get("paymentInfos", [])
                        if payment_infos:
                            commission_rate = payment_infos[0].get("commission_rate", {})
                            self.commission_fee = commission_rate.get("commission_value")
                        return True
                except Exception as e:
                    response.failure(f"Parse payment methods response failed: {str(e)}")
            return False
    
    def get_payment_url(self):
        if not self.merge_payid:
            return False            
        payload = {
            "merge_payid": self.merge_payid,
            "selects": [{
                "amount": 0.0,
                "card_id": "",
                "commission_fee": self.commission_fee,
                "currency": "IDR",
                "paymethod_name": "bank_transfer"
            }],
            "_deviceTime_": self.device_time
        }       
        with self.client.post(
            "/api/AppPay/GetPaymentUrl",
            headers={
                "Accept-Language": "in",
                "Authorization": f"Bearer {self.token}",
                "EcommerceHeader": self.updated_header
            },
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Get payment URL"):
                try:
                    data = response.json()
                    if data.get("status_code") == 0:
                        result = data.get("result", {})
                        self.payrecord_id = result.get("payrecord_id")
                        return True
                except Exception as e:
                    response.failure(f"Parse payment URL response failed: {str(e)}")
            return False
    
    def get_storage_token(self):
        payload = {
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/Users/GetObjectStorageTokenWithExpire", payload, "Get storage token")
    
    def mock_bank_payment(self):
        if not self.payrecord_id:
            return False           
        payload = {
            "payrecord_id": self.payrecord_id,
            "unique_code": "",
            "pay_image": "https://obj.osell.com/osell/app_dev/20250528/image/4448148343599661056.png",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppPay/BankPayed", payload, "Mock bank payment")
    
    def view_order_detail(self):
        if not self.order_id:
            print("rder_id为空")
            return False            
        payload = {
            "order_id": self.order_id,
            "bd_user_id": "",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppOrder/GetOrderDetail", payload, "View order detail")

    def get_order_appstatus(self):
        payload = {
            "_deviceTime_": self.device_time
        }   
        self._make_request("/api/AppOrder/GetOrderAppStatus", payload, "Get order apps tatus")

    def get_order_listpage(self):
        payload = {
            "status": "0",
            "page": 1,
            "size": 20,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppOrder/GetOrderListPage", payload, "Get order list page")
    

#locust -f order_process.py --host=https://service.sit.osell.com