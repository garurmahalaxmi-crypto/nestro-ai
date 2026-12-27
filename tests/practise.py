"""
from enum import Enum
from pydantic import BaseModel,Field
class risklevel(str, Enum):
    safe="safe"
    moderate="moderate"
    critical="critical"

class safetycheck(BaseModel):
    appliances:str
    risk:risklevel
    is_emergency:bool=False

my_check=safetycheck(appliances="washing machine",risk="super_danger")


print("---my first agentic data object---")
print(my_check)
print(f"appliances name:{my_check.appliances}")
print(f"safety level:{my_check.risk.value}")
print(f"is emergency?:{my_check.is_emergency}")

class TriageAssessemnet(BaseModel):
    appliance:str
    risk:risklevel
    is_emergency:bool
    safety_instruction:str"""

 

