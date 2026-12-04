import os
import jwt
from ldap3 import Server, Connection, ALL, SUBTREE, SIMPLE, Tls
import re
import secrets
import ssl
from hmac import compare_digest
from ldap3.utils.conv import escape_filter_chars
from datetime import UTC, datetime, timedelta
from abc import ABC, abstractmethod
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from ..resources.database import get_app_db_session
from ..models.refresh_token import RefreshToken

load_dotenv()

# --- Configurações --- 
# Em desenvolvimento, o processo gera uma chave efêmera se não houver uma adequada.
JWT_SECRET = os.getenv("JWT_SECRET", "")
if len(JWT_SECRET) < 32 or "change-in-production" in JWT_SECRET or "SUA_CHAVE_SECRETA" in JWT_SECRET:
    JWT_SECRET = secrets.token_urlsafe(48)
JWT_EXP_HOURS = int(os.getenv("JWT_EXP_HOURS", 24))
REFRESH_TOKEN_EXP_DAYS = int(os.getenv("REFRESH_TOKEN_EXP_DAYS", 30))
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

# --- Interface e Implementações de Provedor de Autenticação ---

class AuthProviderInterface(ABC):
    """Interface para provedores de autenticação."""
    @abstractmethod
    def authenticate_user(self, username, password) -> dict:
        pass

    @abstractmethod
    def search_user(self, username: str) -> dict:
        pass

class MockAuthProvider(AuthProviderInterface):
    """Provedor de autenticação mock para desenvolvimento offline."""
    DEMO_ACCOUNTS = {
        "admin": ("admin", "administrador"),
        "coordenadora": ("coordenadora", "coordenadora"),
        "marcadora": ("marcadora", "marcadora"),
    }

    def authenticate_user(self, username, password) -> dict:
        login = username.strip().lower()
        # Contas fixas existem apenas na demonstração local explicitamente habilitada.
        # A autorização também exige a associação ativa persistida no banco.
        if (os.getenv("ENV", "development").lower() == "development"
                and os.getenv("SIGEX_DEMO") == "1"
                and login in self.DEMO_ACCOUNTS):
            expected, _role = self.DEMO_ACCOUNTS[login]
            if password and compare_digest(password.encode(), expected.encode()):
                admin_group = "GLO-SEC-HCPE-SETISD" if login == "admin" else None
                return {
                    "username": login,
                    "displayName": ["Administrador SIGEx" if login == "admin" else login.title()],
                    "groups": [admin_group, "Users"] if admin_group else [],
                    "email": f"{login}@demo.invalid",
                    "sigex_provider": "demo",
                }
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid mock credentials",
        )

    def search_user(self, username: str) -> dict:
        """Busca simulada de usuário no AD para desenvolvimento/teste."""
        clean_username = username.strip().lower()
        mock_users = {
            "admin": {
                "exists": True,
                "username": "admin",
                "displayName": "Administrador do Sistema",
                "email": "admin@ebserh.gov.br",
                "department": "SETISD / HC-UFPE"
            },
            "joao.silva": {
                "exists": True,
                "username": "joao.silva",
                "displayName": "João da Silva",
                "email": "joao.silva@ebserh.gov.br",
                "department": "UTI Adulto / HC-UFPE"
            },
            "maria.souza": {
                "exists": True,
                "username": "maria.souza",
                "displayName": "Maria Souza",
                "email": "maria.souza@ebserh.gov.br",
                "department": "Bloco Cirúrgico / HC-UFPE"
            },
            "gestor.unidade": {
                "exists": True,
                "username": "gestor.unidade",
                "displayName": "Gestor da Unidade",
                "email": "gestor.unidade@ebserh.gov.br",
                "department": "Diretoria de Enfermagem / HC-UFPE"
            },
            "medico.exemplo": {
                "exists": True,
                "username": "medico.exemplo",
                "displayName": "Médico do Setor",
                "email": "medico.exemplo@ebserh.gov.br",
                "department": "Clínica Médica / HC-UFPE"
            },
            "enfermeiro.exemplo": {
                "exists": True,
                "username": "enfermeiro.exemplo",
                "displayName": "Enfermeiro do Setor",
                "email": "enfermeiro.exemplo@ebserh.gov.br",
                "department": "UTI Neonatal / HC-UFPE"
            },
            "farmaceutico.exemplo": {
                "exists": True,
                "username": "farmaceutico.exemplo",
                "displayName": "Farmacêutico do Setor",
                "email": "farmaceutico.exemplo@ebserh.gov.br",
                "department": "Farmácia Hospitalar / HC-UFPE"
            }
        }

        if clean_username in mock_users:
            return mock_users[clean_username]
        
        # Se for um formato 'nome.sobrenome', gera um mock dinâmico amigável
        if "." in clean_username:
            parts = clean_username.split(".")
            formatted_name = " ".join([p.capitalize() for p in parts])
            return {
                "exists": True,
                "username": clean_username,
                "displayName": formatted_name,
                "email": f"{clean_username}@ebserh.gov.br",
                "department": "Unidade Hospitalar / HC-UFPE"
            }
        
        return {
            "exists": False,
            "username": username,
            "displayName": "",
            "email": "",
            "department": ""
        }

class ActiveDirectoryAuthProvider(AuthProviderInterface):
    """Provedor de autenticação real usando LDAP/Active Directory (ldap3)."""
    def __init__(self):
        self.ad_url = os.getenv("AD_URL")
        self.ad_basedn = os.getenv("AD_BASEDN")
        self.ad_bind_user = os.getenv("AD_BIND_USER")
        self.ad_bind_password = os.getenv("AD_BIND_PASSWORD")
        if not self.ad_url or not self.ad_basedn:
            raise RuntimeError("Active Directory is not configured. Check .env file.")

    def authenticate_user(self, username, password) -> dict:
        try:
            server = Server(self.ad_url, get_info=ALL, tls=Tls(validate=ssl.CERT_REQUIRED), connect_timeout=5)
            user_bind_dn = f"EBSERHNET\\{username}"
            
            # Autenticação inicial (Bind)
            conn = Connection(server, user=user_bind_dn, password=password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            conn.bind()

            # Se chegamos aqui, o bind foi bem sucedido.
            # Agora buscamos informações do usuário e seus grupos.
            search_conn = conn
            if self.ad_bind_user and self.ad_bind_password:
                # Opcional: usar um usuário de serviço para buscas se o usuário logado tiver restrições
                search_conn = Connection(server, user=self.ad_bind_user, password=self.ad_bind_password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
                search_conn.bind()

            search_filter = f"(&(objectClass=user)(sAMAccountName={escape_filter_chars(username)}))"
            search_conn.search(self.ad_basedn, search_filter, search_scope=SUBTREE, attributes=['*'])

            if not search_conn.entries:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User found during bind but search returned no data.")

            user_entry = search_conn.entries[0]
            user_info = {"username": username}
            groups = []

            # Extração de atributos selecionados para evitar problemas de serialização (como datetime)
            allowed_attrs = {
                'displayName': 'displayName',
                'mail': 'email',
                'title': 'title',
                'department': 'department',
                'employeeNumber': 'employeeNumber',
                'givenName': 'givenName',
                'userPrincipalName': 'userPrincipalName'
            }
            
            for attr_name in user_entry.entry_attributes:
                value = user_entry[attr_name].value
                attr_lower = attr_name.lower()
                
                if attr_lower == 'memberof':
                    raw_groups = value if isinstance(value, list) else [value]
                    for group_dn in raw_groups:
                        match = re.match(r'CN=([^,]+)', group_dn)
                        if match:
                            groups.append(match.group(1))
                    user_info['groups'] = groups
                elif attr_name in allowed_attrs:
                    # Garante que o valor seja SEMPRE uma lista de strings para o frontend
                    if isinstance(value, list):
                        user_info[allowed_attrs[attr_name]] = [str(v) for v in value]
                    else:
                        user_info[allowed_attrs[attr_name]] = [str(value)] if value is not None else []

            # Garante que groups sempre exista
            if 'groups' not in user_info:
                user_info['groups'] = []

            # Limpeza das conexões
            if search_conn != conn:
                search_conn.unbind()
            conn.unbind()
            
            return user_info

        except Exception as e:
            # Tratamento de erros específicos do ldap3 ou genéricos
            error_str = str(e)
            if "invalidCredentials" in error_str:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
            elif "server not available" in error_str.lower():
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AD server is down or unreachable")
            else:
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Falha na autenticação institucional.")

    def search_user(self, username: str) -> dict:
        """Busca dados de um usuário no AD pelo login (sAMAccountName) sem efetuar login dele."""
        try:
            server = Server(self.ad_url, get_info=ALL, tls=Tls(validate=ssl.CERT_REQUIRED), connect_timeout=5)
            if self.ad_bind_user and self.ad_bind_password:
                conn = Connection(server, user=self.ad_bind_user, password=self.ad_bind_password, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            else:
                conn = Connection(server, authentication=SIMPLE, check_names=True, raise_exceptions=True)
            
            conn.bind()
            search_filter = f"(&(objectClass=user)(sAMAccountName={escape_filter_chars(username)}))"
            conn.search(self.ad_basedn, search_filter, search_scope=SUBTREE, attributes=['displayName', 'mail', 'department', 'title', 'sAMAccountName'])

            if not conn.entries:
                conn.unbind()
                return {
                    "exists": False,
                    "username": username,
                    "displayName": "",
                    "email": "",
                    "department": ""
                }

            entry = conn.entries[0]
            display_name = str(entry.displayName.value) if 'displayName' in entry and entry.displayName.value else username
            email = str(entry.mail.value) if 'mail' in entry and entry.mail.value else ""
            department = str(entry.department.value) if 'department' in entry and entry.department.value else "HC-UFPE / EBSERH"

            conn.unbind()
            return {
                "exists": True,
                "username": username,
                "displayName": display_name,
                "email": email,
                "department": department
            }
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Falha ao consultar Active Directory."
            )

# --- AuthHandler Principal ---

class AuthHandler:
    def __init__(self):
        # Lógica de troca: decide qual provedor usar na inicialização
        ad_url = os.getenv("AD_URL")
        if ad_url and "ad.domain.local" not in ad_url:
            print("INFO: Using Active Directory authentication.")
            self.provider: AuthProviderInterface = ActiveDirectoryAuthProvider()
        elif os.getenv("ENV", "development").lower() == "production":
            raise RuntimeError("Configure o Active Directory para produção.")
        else:
            print("WARNING: AD environment variables not found or template default. Using Mock authentication.")
            self.provider: AuthProviderInterface = MockAuthProvider()

    def authenticate_user(self, username, password):
        user = self.provider.authenticate_user(username, password)
        if isinstance(self.provider, ActiveDirectoryAuthProvider):
            user["sigex_provider"] = "ok_ad"
        return user

    def search_ad_user(self, username: str) -> dict:
        return self.provider.search_user(username)

    def create_access_token(self, data: dict, expires_delta: timedelta | None = None):
        to_encode = data.copy()
        if 'username' in to_encode:
            to_encode['sub'] = to_encode['username']
        
        # Use o tempo Unix (timestamp) para garantir serialização JSON
        expire = datetime.now(UTC) + (expires_delta or timedelta(hours=JWT_EXP_HOURS))
        to_encode.update({"exp": int(expire.timestamp())})
        
        if not JWT_SECRET:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="JWT_SECRET not configured")
        return jwt.encode(to_encode, JWT_SECRET, algorithm="HS256")

    async def create_refresh_token(self, user_id: str, groups: list, db: AsyncSession) -> str:
        refresh_token_string = secrets.token_urlsafe(64)
        expires_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=REFRESH_TOKEN_EXP_DAYS)
        new_refresh_token = RefreshToken(user_id=user_id, token=refresh_token_string, groups=groups, expires_at=expires_at)
        db.add(new_refresh_token)
        await db.commit()
        return refresh_token_string

    async def verify_refresh_token(self, refresh_token: str, db: AsyncSession):
        stmt = select(RefreshToken).where(RefreshToken.token == refresh_token)
        result = await db.execute(stmt)
        token_obj = result.scalar_one_or_none()
        if not token_obj or token_obj.expires_at < datetime.now(UTC).replace(tzinfo=None):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
        return token_obj

    async def invalidate_refresh_token(self, refresh_token: str, db: AsyncSession):
        stmt = delete(RefreshToken).where(RefreshToken.token == refresh_token)
        await db.execute(stmt)
        await db.commit()

    def decode_token(self, token: str = Depends(oauth2_scheme)):
        try:
            if not JWT_SECRET:
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="JWT_SECRET not configured")
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

# Instância única que será usada em toda a aplicação
auth_handler = AuthHandler()
