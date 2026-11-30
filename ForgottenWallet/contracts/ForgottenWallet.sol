// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title Vault - "Forgotten Wallet" CTF challenge
/// @notice Goal: make `solved` true by calling `unlock` with a key whose hash
///         matches the stored hash. Don't try to break keccak256.
///         Think about what the chain remembers about how this instance was set up.
contract Vault {
    enum State {
        Locked,
        Unlocked
    }

    address public immutable owner;
    bytes32 private keyHash;
    bool public initialized;
    State public state;

    event Initialized(bytes32 indexed keyHash);
    event Unlocked(address indexed solver);

    constructor() {
        owner = msg.sender;
        state = State.Locked;
    }

    /// @dev Called ONCE by the challenge infra in its own transaction.
    function initialize(bytes32 secret) external {
        require(msg.sender == owner, "not owner");
        require(!initialized, "already initialized");
        initialized = true;
        keyHash = keccak256(abi.encode(secret));
        emit Initialized(keyHash);
    }

    function unlock(bytes32 key) external {
        require(initialized, "not initialized");
        require(keccak256(abi.encode(key)) == keyHash, "wrong key");
        state = State.Unlocked;
        emit Unlocked(msg.sender);
    }
}
