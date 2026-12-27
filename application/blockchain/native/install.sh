#!/usr/bin/env bash
set -euo pipefail
[[ $(uname -sm) = "Linux x86_64" ]] || { echo 'Use Linux x86-64 or WSL2 x86-64'; exit 1; }
root="${1:?Provide a directory for the Fabric tools}"
mkdir -p "$root"
cd "$root"
curl --fail -LsS --retry 3 https://github.com/hyperledger/fabric/releases/download/v2.5.12/hyperledger-fabric-linux-amd64-2.5.12.tar.gz -o fabric.tgz
curl --fail -LsS --retry 3 https://github.com/hyperledger/fabric-ca/releases/download/v1.5.15/hyperledger-fabric-ca-linux-amd64-1.5.15.tar.gz -o ca.tgz
echo "248be10de7f030a85eaecee118043e84f7b107aa3a8d3c48e6208f5fce0543b6  fabric.tgz" | sha256sum -c -
echo "a4831c233ab7c1d9e039dc5badf4cf890719358442b5042f12d94b1d6f919289  ca.tgz" | sha256sum -c -
tar xzf fabric.tgz
tar xzf ca.tgz
bin/peer version
