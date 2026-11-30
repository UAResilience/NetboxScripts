from extras.scripts import Script
from netbox_dns.models import (Zone, Record)
from netbox_dns.choices import (RecordTypeChoices)


class DNSZoneReconciliation(Script):

    class Meta:
        name = "DNS Zone Reconciliation"
        description = (
            "Reassign existing A records to a newly created "
            "DNS Zone when their FQDN belongs to that Zone."
        )
        commit_default = False

    def run(self, data, commit):

        # 1. Event Rule - New DNS Zone created

        NEW_DNS_ZONE_ID = data.get("id")
        NEW_DNS_ZONE_OBJECT = Zone.objects.get(pk=NEW_DNS_ZONE_ID)

        NEW_DNS_ZONE = NEW_DNS_ZONE_OBJECT.name
        self.log_info( f"Target Zone: {NEW_DNS_ZONE}", NEW_DNS_ZONE_OBJECT)

        NEW_DNS_ZONE_SPLITTED = NEW_DNS_ZONE.split(".")
    
        NEW_DNS_ZONE_TIER = len(NEW_DNS_ZONE.split("."))        
        self.log_info( f"Target Zone Len: {NEW_DNS_ZONE_TIER}")

        zone_tier = NEW_DNS_ZONE_TIER

        while zone_tier != 2:
            zone_tier -= 1
            CANDIDATE_DNS_ZONE = ".".join(NEW_DNS_ZONE_SPLITTED[NEW_DNS_ZONE_TIER - zone_tier:])
            self.log_info(f"Posible zone to check: {CANDIDATE_DNS_ZONE}")

            CANDIDATE_DNS_ZONE_OBJECT = Zone.objects.filter(name=CANDIDATE_DNS_ZONE).first()

            if CANDIDATE_DNS_ZONE_OBJECT:
                self.log_info(f"Candidate {CANDIDATE_DNS_ZONE} zone exist with id: {CANDIDATE_DNS_ZONE_OBJECT.id}", CANDIDATE_DNS_ZONE_OBJECT)

                CANDIDATE_RECORDS = Record.objects.filter(zone_id=CANDIDATE_DNS_ZONE_OBJECT.id, type=RecordTypeChoices.A)

                if not CANDIDATE_RECORDS or CANDIDATE_RECORDS == []:
                    self.log_info(f"The are no DNS Records type A exist")
                
                else:
                    self.log_info(f"The are {len(CANDIDATE_RECORDS)} DNS Records: {CANDIDATE_RECORDS.values("id", "fqdn")}")

                    for RECORD_OBJECT in CANDIDATE_RECORDS:
                        self.log_info(f"Start inspect {RECORD_OBJECT} for simmiliarity", RECORD_OBJECT)

                        if RECORD_OBJECT.fqdn == NEW_DNS_ZONE + ".":
                            self.log_info(f"Record {RECORD_OBJECT.id} need to be removed.", RECORD_OBJECT)
                            RECORD_OBJECT.delete()
                            
                        elif RECORD_OBJECT.fqdn.endswith("." + NEW_DNS_ZONE + "."):
                            self.log_info(f"Record {RECORD_OBJECT.id} need to be reasign", RECORD_OBJECT)
                            
                            RECORD_OBJECT.snapshot()                      # знімок для change log  
                            RECORD_OBJECT.zone = NEW_DNS_ZONE_OBJECT
                            RECORD_OBJECT.name = RECORD_OBJECT.fqdn[: -len("." + NEW_DNS_ZONE + ".") ]

                            RECORD_OBJECT._changelog_message = "Moved to new zone with update"  # опційно  
                            RECORD_OBJECT.full_clean()  
                            RECORD_OBJECT.save()
                            self.log_info(f"Record {RECORD_OBJECT.id} reasigned to new DNS Zone {NEW_DNS_ZONE_OBJECT.id}", RECORD_OBJECT)    
                            
                        else:
                            self.log_info(f"The are no action needed for {RECORD_OBJECT.fqdn}", RECORD_OBJECT)
                            continue

            else:
                self.log_info(f"The are no DNS Zone in netbox for candidate {CANDIDATE_DNS_ZONE}")
