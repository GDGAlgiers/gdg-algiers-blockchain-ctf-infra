import json
import secrets
from pathlib import Path

import sandbox
from web3 import Web3


def set_balance(web3: Web3, account_address: str, amount: int):
    result = web3.provider.make_request(
        "anvil_setBalance",
        [account_address, hex(amount)]
    )
    if "error" in result:
        raise RuntimeError(f"Failed to fund player account: {result['error']}")
    if web3.eth.get_balance(account_address) < amount:
        raise RuntimeError("Failed to fund player account")


def deploy(web3: Web3, deployer_address: str, deployer_privateKey: str, player_address: str) -> str:
    contract_info = json.loads(Path("compiled/Setup.sol/Setup.json").read_text())
    abi = contract_info["abi"]
    bytecode = contract_info["bytecode"]["object"]

    contract = web3.eth.contract(abi=abi, bytecode=bytecode)
    secret = secrets.token_bytes(32)
    construct_txn = contract.constructor(player_address, secret).build_transaction(
        {
            "from": deployer_address,
            "nonce": web3.eth.get_transaction_count(deployer_address),
        }
    )

    tx_create = web3.eth.account.sign_transaction(construct_txn, deployer_privateKey)
    tx_hash = web3.eth.send_raw_transaction(tx_create.raw_transaction)

    rcpt = web3.eth.wait_for_transaction_receipt(tx_hash)
    if rcpt.status != 1 or not rcpt.contractAddress:
        raise RuntimeError("Failed to deploy Setup contract")

    set_balance(web3, player_address, Web3.to_wei(1, "ether"))

    return rcpt.contractAddress


def pre_tx_hook(data, node_info):
    return 200, ""


def post_tx_hook(data, response, node_info):
    return 200, ""


app = sandbox.run_launcher(
    deploy,
    pre_tx_hook=pre_tx_hook,
    post_tx_hook=post_tx_hook
)
