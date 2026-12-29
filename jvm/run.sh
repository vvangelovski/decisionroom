set -eu
cp="$FEEL_JAR:$MVEL_JAR"
for jar in "$DROOLS_BIN"/*.jar;do
case "${jar##*/}" in mvel2-*|kie-ci-*|kie-maven-*|maven-*|*maven-integration*) continue;; esac
cp="$cp:$jar"
done
java -cp "$cp" Compare.java > samples.csv
