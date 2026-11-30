//SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {LuckyCoin} from "./LuckyCoin.sol";

contract Setup {
    LuckyCoin public immutable coin;
    address public immutable player;

    constructor(address playerAddress) {
        player = playerAddress;
        coin = new LuckyCoin();
    }

    function isSolved() external view returns (bool) {
        return coin.streak() >= coin.TARGET_STREAK();
    }
}
