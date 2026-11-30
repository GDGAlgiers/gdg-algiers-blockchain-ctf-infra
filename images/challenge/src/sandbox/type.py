from dataclasses import dataclass, field, asdict
from typing import List, Optional

@dataclass
class AccountInfo:
    address: str
    private_key: str
    public_key: str

@dataclass
class NodeInfo:
    port: str
    accounts: List[AccountInfo]
    pid: int
    uuid: str
    team: str
    seed: str
    contract_addr: Optional[str] = None
    # Bearer token for clients that use the RPC URL outside the browser session.
    rpc_token: Optional[str] = None

    def __post_init__(self):
        # Convert dicts to AccountInfo instances
        if isinstance(self.accounts, list):
            self.accounts = [AccountInfo(**acc) if isinstance(acc, dict) else acc for acc in self.accounts]

    def to_dict(self, include_secrets: bool = True):
        data = asdict(self)
        if not include_secrets:
            data["seed"] = ""
            data["rpc_token"] = None
            for account in data["accounts"]:
                account["private_key"] = ""
        return data
