import argparse

from casperlab import CasperLab

parser = argparse.ArgumentParser()
parser.add_argument("domain")
args = parser.parse_args()
for result in CasperLab().domains.check(args.domain)["results"]:
    print(result["name"], result["available"], result.get("error") or "")
