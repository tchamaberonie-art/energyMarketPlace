// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract EnergyMarketplace {
    mapping(address => uint256) public energyBalance;

    event EnergyBought(address indexed buyer, address indexed seller, uint256 tokens);
    event EnergySynced(address indexed prosumer, uint256 newBalance);

    // Mint tokens (legacy: keeps stacking)
    function mintEnergy(address prosumer, uint256 amount) public {
        energyBalance[prosumer] += amount;
    }

    // New: Set exact token balance (used for syncing simulation)
    function setEnergy(address prosumer, uint256 amount) public {
        energyBalance[prosumer] = amount;
        emit EnergySynced(prosumer, amount);
    }

    // Buy energy from seller
    function buyEnergy(address seller, uint256 amount) public {
        require(energyBalance[seller] >= amount, "Seller has not enough tokens");

        energyBalance[seller] -= amount;
        energyBalance[msg.sender] += amount;

        emit EnergyBought(msg.sender, seller, amount);
    }

    // Get balance
    function getBalance(address user) public view returns (uint256) {
        return energyBalance[user];
    }
}
