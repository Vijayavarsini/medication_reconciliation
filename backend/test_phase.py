from backend.app.services.drug_knowledge_service import drug_knowledge_service

print("WARNINGS:")
print(drug_knowledge_service.get_warnings("heparin"))

print("\nINTERACTIONS:")
print(drug_knowledge_service.get_interactions("heparin"))