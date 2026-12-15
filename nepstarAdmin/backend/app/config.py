"""Application configuration via Pydantic Settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "mysql+aiomysql://root:root@localhost:3306/smart_admin"
    CONFIG_DATABASE_URL: str = ""
    NEPSTAR_DATABASE_URL: str = ""  # 系统表所在库；AI 咨询写会话要求显式指向 nepstar
    AI_CONSULT_TOKEN_HMAC_KEY: str = ""  # 匿名聊天凭证摘要密钥；未配置时禁止签发/读取聊天
    # 未设置时由 nepstar.settings.enabled 控制（新设置默认开启）；显式 false 为部署硬禁用。
    # true 不会覆盖后台已保存的关闭状态。运行环境未就绪时，服务仍不可用。
    AI_CONSULT_GUEST_ENABLED: bool | None = None
    AI_CONSULT_SESSIONS_ENABLED: bool | None = None
    AI_CONSULT_ANSWERS_ENABLED: bool | None = None
    AI_CONSULT_OPERATIONS_READY: bool | None = None
    AI_CONSULT_PROVIDER: str = "disabled"  # 仅支持显式配置的 openai_compatible；默认绝不外发
    AI_CONSULT_PROVIDER_BASE_URL: str = ""
    AI_CONSULT_PROVIDER_API_KEY: str = ""  # 仅从服务端环境读取，不入库、不回显
    AI_CONSULT_PROVIDER_MODEL: str = ""
    AI_CONSULT_PROVIDER_ALLOWED_HOSTS: str = ""  # 精确主机名白名单，逗号分隔；不支持通配符
    AI_CONSULT_PROVIDER_TIMEOUT_SECONDS: float = 20.0
    # 部署辅助信息，应用运行时不读取；声明出来是为了让含这些键的 .env 通过 extra 校验
    SERVER_IP: str = ""
    SERVER_USER: str = ""
    SERVER_PSW: str = ""
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_EXPIRATION_SECONDS: int = 7200
    JWT_ALGORITHM: str = "HS256"
    LOGIN_MAX_FAILURES: int = 5
    LOCKOUT_MINUTES: int = 30
    PASSWORD_MIN_LENGTH: int = 8
    DEFAULT_LANG: str = "zh-CN"
    LOG_LEVEL: str = "INFO"
    COMPANY_ID: str = "225721"  # 全局设备过滤——所有设备查询强制限制此company_id
    DEPT_ID: str = "225721"  # 全局报告部门过滤——所有检测报告查询强制限制此dept_id
    REPORT_BASE_URL: str = "https://kj101.jiankangzhan.com/common.html"  # 检测报告展示页基础URL
    # 阿里云 OSS —— 商品图片存储（bucket 名称固定 nepstar；凭据只存 .env，禁止入库/入代码）
    OSS_BUCKET: str = "nepstar"
    OSS_ENDPOINT: str = ""  # 例 oss-cn-hangzhou.aliyuncs.com（来自 .env）
    OSS_ACCESSKEY_ID: str = ""
    OSS_ACCESSKEY_KEY: str = ""
    # 商品图片上传约束（前端上传控件需与此一致）
    OSS_UPLOAD_MAX_BYTES: int = 10 * 1024 * 1024  # 单张 ≤ 10MB
    PRODUCT_MAX_IMAGE_COUNT: int = 10  # 单商品图片总数上限
    # 批量导入时图片文件名匹配不到素材库所用的内置占位图（相对路径）
    DEFAULT_IMAGE_URL: str = "/api/v1/assets/default-product.png"
    EXCEL_IMPORT_MAX_BYTES: int = 10 * 1024 * 1024  # Excel 导入文件大小上限
    # 报告数据源 MongoDB（报告文档，只读）。连接串只存 .env，禁止入代码
    MONGODB_URL: str = ""
    MONGODB_DB: str = "receive_report"  # 报告文档所在库
    MONGODB_COLLECTION: str = "reportV2Info"  # 报告文档集合
    MONGODB_TIMEOUT_MS: int = 2500  # 单次查询超时，须落在接口 3 秒预算内（FR-038、SC-013）
    # 报告展示固定值（本阶段不做后台可配置化，FR-020）
    REPORT_WARNING_THRESHOLD: int = 70  # 总分低于此值进入警示状态
    REPORT_LIFE_EXPECTANCY_BASE: float = 86.8  # 健康预期寿命基准年寿（FR-045）
    REPORT_LEGACY_HEALTH_ADVICE_ENABLED: bool = True  # 默认向旧报告服务查询建议
    REPORT_AI_CONSULT_ENABLED: bool = True
    REPORT_AI_CONSULT_TITLE: str = "AI 长寿咨询"
    REPORT_AI_CONSULT_ENTRY_TYPE: str = "route"
    REPORT_AI_CONSULT_ENTRY_URL: str = "/ai-consult"
    REPORT_SAVE_ENABLED: bool = False  # 保存报告按钮当前隐藏
    # 海王报告推送/拉取集成。凭据与地址只存 .env，禁止入库/入代码/返回前端。
    HAIXIN_APP_KEY: str = ""
    HAIXIN_APP_SECRET: str = ""
    HAIXIN_APP_KEYS: dict[str, str] = {}  # 拉取验签的新旧凭据映射 {appKey: secret}
    HAIXIN_PUSH_URL: str = ""
    HAIXIN_PUSH_ENABLED: bool = False
    HAIXIN_PUSH_METHOD: str = "POST"
    HAIXIN_PUSH_TIMEOUT_SECONDS: float = 5.0
    HAIXIN_PUSH_FIELD_MAP: dict[str, str] = {}
    HAIXIN_SIGN_TOLERANCE_SECONDS: int = 600
    HAIXIN_PULL_DEFAULT_DAYS: int = 1
    HAIXIN_PULL_MAX_DAYS: int = 31
    HAIXIN_PULL_DEFAULT_PAGE_SIZE: int = 50
    HAIXIN_PULL_MAX_PAGE_SIZE: int = 100
    HAIXIN_AUTO_MAX_FAILED_ATTEMPTS: int = 3  # 同一 reportId 自动失败记录上限

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
