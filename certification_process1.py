from locust import HttpUser, task, between
import random
import base64
import json
import time
from faker import Faker
import pymysql

# 加载用户凭证
def load_user_credentials():
    with open('user_credentials.json', 'r', encoding='utf-8') as f:
        return json.load(f)

USER_CREDENTIALS = load_user_credentials()

class OSELLVipAuthUser(HttpUser):
    wait_time = between(1, 3)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not USER_CREDENTIALS:
            raise Exception("No user credentials available for testing")
        self.available_users = USER_CREDENTIALS.copy()  # 可用用户池
        self.current_user = None
           
    def on_start(self):
        # 初始化Faker生成测试数据
        self.fake = Faker()        
        self._init_db_connection()
        self._get_next_user()  # 获取下一个可用用户
        
    def on_stop(self):
        """测试结束时关闭数据库连接"""
        if hasattr(self, 'db_conn') and self.db_conn:
            try:
                self.db_conn.close()
            except Exception:
                pass

    def _init_db_connection(self):
        try:
            self.db_conn = pymysql.connect(
                host="182.254.170.240",
                user="dinoyx_sit",
                password="Abv9swbh2wk)VG2YBiC",
                database="osell_global_sit",
                connect_timeout=5,
                cursorclass=pymysql.cursors.DictCursor
            )
        except pymysql.MySQLError as e:
            print(f"数据库连接失败: {str(e)}")
            self.environment.runner.quit()

    def _get_next_user(self):
        """获取下一个可用用户"""
        if not self.available_users:
            print("没有更多可用用户，停止测试")
            self.environment.runner.quit()
            return False
            
        self.current_user = random.choice(self.available_users)
        self.available_users.remove(self.current_user)  # 从池中移除已用用户
        
        self.device_time = str(int(time.time() * 1000))
        self.update_ecommerce_header()
        self.token = self.user_login()
        
        if not self.token:
            return self._get_next_user()  # 登录失败，尝试下一个用户
            
        self.country_id = "7474"
        self.province_id = "10252"
        self.city_id = "12355"
        self.county_id = "15305"
        
        # 确保用户状态是可认证状态
        if not self._ensure_user_auth_status():
            return self._get_next_user()
            
        return True

    def _ensure_user_auth_status(self):
        """确保用户处于可认证状态(无记录或状态为2)，否则将其状态重置为2"""
        try:
            with self.db_conn.cursor() as cursor:
                # 查询用户当前状态
                sql = """
                SELECT v.status_int 
                FROM xlg_members_vip v 
                JOIN xlg_members m ON v.member_id = m.id 
                WHERE m.phone = %s
                """
                cursor.execute(sql, (self.current_user["username"],))
                result = cursor.fetchone()            
                if not result:
                    # 没有VIP记录，可以认证
                    print(f"用户 {self.current_user['username']} 没有VIP记录，允许认证")
                    return True               
                status = result.get('status_int')           
                if status == 2:
                    # 状态为驳回，可以认证
                    print(f"用户 {self.current_user['username']} 状态为驳回(2)，允许认证")
                    return True
                elif status in (0, 1):
                    # 状态为0(未认证)或1(已认证)，需要重置为驳回状态
                    print(f"用户 {self.current_user['username']} 状态为{status}，正在重置为驳回状态...")
                    update_sql = """
                    UPDATE xlg_members_vip v 
                    JOIN xlg_members m ON v.member_id = m.id 
                    SET v.status_int = 2 
                    WHERE m.phone = %s
                    """
                    cursor.execute(update_sql, (self.current_user["username"],))
                    self.db_conn.commit()
                    print(f"已重置用户 {self.current_user['username']} 状态为驳回(2)")
                    return True
                else:
                    # 其他状态不允许认证
                    print(f"用户 {self.current_user['username']} 状态 {status} 不允许认证")
                    return False                    
        except Exception as e:
            print(f"检查并更新用户状态失败: {str(e)}")
            if hasattr(self, 'db_conn'):
                self.db_conn.rollback()
            return False
    
    def _reset_auth_status(self):
        """重置认证状态为驳回(2)"""
        try:
            with self.db_conn.cursor() as cursor:
                sql = """
                UPDATE xlg_members_vip v 
                JOIN xlg_members m ON v.member_id = m.id 
                SET v.status_int = 2 
                WHERE m.phone = %s
                """
                cursor.execute(sql, (self.current_user["username"],))
                self.db_conn.commit()
                print(f"已重置用户 {self.current_user['username']} 的认证状态为驳回")
                return True
        except Exception as e:
            print(f"重置认证状态失败: {str(e)}")
            self.db_conn.rollback()
            return False
    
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
            "username": self.current_user["username"],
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
    def full_vip_auth_flow(self):
        # 1. 获取VIP认证详情
        self.get_vip_auth_detail()
        
        # 2. 获取认证协议
        self.get_auth_agreement()
        
        # 3. 获取认证页面信息
        self.get_auth_page()
        
        # 4. 获取地区信息
        self.get_regions()
        
        # 5. 提交认证信息
        if self.submit_auth_info():
            # 6. 查看认证消息
            self.show_auth_message()
            
            # 7. 提交后自动跳转的VIP认证详情，且数据库更改状态为驳回方便下次使用
            self.get_vip_auth_detail_after_submit()
            
            # 重置状态为驳回
            self._reset_auth_status()
            
            # 获取下一个用户继续测试
            self._get_next_user()
        else:
            # 提交失败，尝试获取下一个用户
            self._get_next_user()
        
        # 8. 会员中心信息
        self.get_vip_info()
        self.modify_userinfo()
    
    def get_vip_auth_detail(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/VipAuth/AppVipAuthDetail", payload, "Get VIP auth detail")
    
    def get_auth_agreement(self):
        payload = {
            "scene": 1,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/VipAuth/GetAuthAgreement", payload, "Get auth agreement")
    
    def get_auth_page(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/VipAuth/GetAuthPage", payload, "Get auth page")
    
    def get_regions(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/Public/GetRegions", payload, "Get regions")
    
    def submit_auth_info(self):
        name = self.fake.name()
        email = self.fake.email()
        birthday = self.fake.date_of_birth(minimum_age=18, maximum_age=60).strftime('%Y-%m-%d')       
        payload = {
            "vip_selfie_location": 10,
            "name": name,
            "identity_card_no": self.generate_id_number(),
            "birthday": birthday,
            "email": email,
            "identity_info": "https://obj.osell.com/osell/app_dev/20250529/image/4448560420935958528.png",
            "main_type": "10",
            "address": self.fake.address(),
            "country": self.country_id,
            "province": self.province_id,
            "city": self.city_id,
            "county": self.county_id,
            "belong_platform": 1,
            "online_shop_name": f"Shop {random.randint(1, 100)}",
            "online_shop_address": self.fake.address(),
            "trade_type": "10",
            "selfie_photo": "https://obj.osell.com/osell/app_dev/20250529/image/4448560419316957184.jpg",
            "_deviceTime_": self.device_time
        }
        
        with self.client.post(
            "/api/VipAuth/SubmitAppVipAuth",
            headers=self._get_auth_headers(),
            json=payload,
            catch_response=True
        ) as response:
            if self._check_response(response, "Submit auth info"):
                print(f"用户 {self.current_user['username']} 认证提交成功")
                return True
            else:
                print(f"用户 {self.current_user['username']} 认证提交失败")
                return False
    
    def show_auth_message(self):
        payload = {"_deviceTime_": self.device_time}
        self._make_request("/api/AppManagement/ShowAuthenticationMessage", payload, "Show auth message")
    
    def get_vip_auth_detail_after_submit(self):
        payload = {
            "scene": 1,
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/VipAuth/AppVipAuthDetail", payload, "Get VIP auth detail after submit")
    
    def get_vip_info(self):
        payload = {"_deviceTime_":self.device_time}
        self._make_request("/api/Users/GetAppVipInfo", payload, "Get VIP info")

    def modify_userinfo(self):
        payload = {
            "type": 3,
            "value": "1",
            "_deviceTime_": self.device_time
        }
        self._make_request("/api/AppLoginPage/ModifyUserInfo", payload, "Modify user info")
    
    def generate_id_number(self):
        """生成随机身份证号"""
        return f"{random.randint(100000, 999999)}{random.randint(1900, 2020)}{random.randint(10, 12)}{random.randint(10, 28)}{random.randint(1000, 9999)}"
    


#locust -f certification_process1.py --host=https://service.sit.osell.com