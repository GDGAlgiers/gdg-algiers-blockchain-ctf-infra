// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title LuckyCoin - "Lucky Coin" CTF challenge
/// @notice Goal: win `TARGET_STREAK` coin flips in a row.
///         Guessing by hand has a 1/1024 chance. Is the coin really random?
contract LuckyCoin {

    uint256 public constant TARGET_STREAK = 10;

    address public immutable owner;
    uint256 public streak;
    uint256 public lastBlock;

    event Flipped(address indexed caller, bool guess, bool outcome, uint256 streak);
    event Solved(address indexed solver);

    constructor() {
        owner = msg.sender;
    }

    /// @notice Guess the coin: true = heads, false = tails.
    function flip(bool guess) external {
        require(lastBlock != block.number, "one flip per block");
        lastBlock = block.number;

        bool outcome = uint256(blockhash(block.number - 1)) % 2 == 0;

        if (guess == outcome) {
            streak++;
        } else {
            streak = 0;
        }

        emit Flipped(msg.sender, guess, outcome, streak);

        if (streak >= TARGET_STREAK) {
            emit Solved(msg.sender);
        }
    }
}
