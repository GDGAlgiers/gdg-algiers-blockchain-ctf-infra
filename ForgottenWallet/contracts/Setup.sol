//SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Vault} from "./ForgottenWallet.sol";

contract Setup {
    Vault public immutable vault;
    address public immutable player;

    constructor(address playerAddress, bytes32 secret) {
        player = playerAddress;
        vault = new Vault();
        vault.initialize((keccak256(abi.encode(secret))));
    }

    function isSolved() external view returns (bool) {
        return vault.state() == Vault.State.Unlocked;
    }
}