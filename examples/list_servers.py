from casperlab import CasperLab

for vm in CasperLab().vps.list():
    print(vm["id"], vm["name"], vm["status"])
