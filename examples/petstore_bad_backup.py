"""
petstore_bad.py - FastAPI implementation with INTENTIONAL spec drift
This file has 10 drift issues for Spec Guard to detect and fix
"""

from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, List

app = FastAPI(title="Pet Store API - BAD VERSION")

pets_db = []
next_id = 1

class PetCreate(BaseModel):
    name: str
    species: str
    age: Optional[int] = None

class Pet(BaseModel):
    id: int
    name: str
    species: str
    age: Optional[int] = None

# DRIFT 1 & 2: Missing limit validation and species enum validation
@app.get("/pets")
async def list_pets(
    limit: Optional[int] = None,
    species: Optional[str] = None
):
    result = pets_db
    if species:
        result = [p for p in result if p["species"] == species]
    if limit:
        result = result[:limit]
    return result

# DRIFT 3, 4, 5: Missing validation, wrong status code, no enum check
@app.post("/pets")
async def create_pet(pet: PetCreate):
    global next_id
    new_pet = {
        "id": next_id,
        "name": pet.name,
        "species": pet.species,
        "age": pet.age
    }
    pets_db.append(new_pet)
    next_id += 1
    return new_pet  # Should be 201!

# DRIFT 6 & 7: pet_id not typed as int, missing 404 handling
@app.get("/pets/{pet_id}")
async def get_pet(pet_id: str):  # Should be int!
    for pet in pets_db:
        if pet["id"] == int(pet_id):
            return pet
    return None  # Should return 404!

# DRIFT 8 & 9: Wrong status code, missing 404 handling
@app.delete("/pets/{pet_id}")
async def delete_pet(pet_id: int):
    global pets_db
    pets_db = [p for p in pets_db if p["id"] != pet_id]
    return {"message": "Pet deleted"}  # Should be 204!

# DRIFT 10: Undocumented endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy"}