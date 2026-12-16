#!/usr/bin/env bash
# Phase 6 pilot: run Stack Sage's audit scenarios in the XMage rules engine. Free, local.
# Needs: brew install openjdk@17 maven   (about 2 minutes to build, 15 seconds to test)
set -euo pipefail
MAGE="${MAGE:-$HOME/src/mage}"
export JAVA_HOME="${JAVA_HOME:-/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home}"
export PATH="$JAVA_HOME/bin:$PATH"
here="$(cd "$(dirname "$0")" && pwd)"

[ -d "$MAGE" ] || git clone --depth 1 https://github.com/magefree/mage.git "$MAGE"
mkdir -p "$MAGE/Mage.Tests/src/test/java/org/mage/test/stacksage"
cp "$here/StackSagePilotTest.java" "$MAGE/Mage.Tests/src/test/java/org/mage/test/stacksage/"
cd "$MAGE"
[ -d Mage.Tests/target/classes ] || mvn -B -T 1C install -DskipTests -pl Mage.Tests -am
cd Mage.Tests
mvn -B test -Dtest=StackSagePilotTest -Dsurefire.failIfNoSpecifiedTests=false | grep -E "Tests run:|FAIL|AssertionError"
