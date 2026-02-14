"""
petstore_bad.py - FastAPI implementation with INTENTIONAL spec drift
This file has 10 drift issues for Spec Guard to detect and fix
"""

from enum import Enum
from fastapi import FastAPI, Query, HTTPException, Path
from pydantic import BaseModel
from typing import Optional, List

app = FastAPI(title="Pet Store API - BAD VERSION")

pets_db = []
next_id = 1

class Species(str, Enum):
    dog = "dog"
    cat = "cat"
    bird = "bird"
    fish = "fish"

class PetCreate(BaseModel):
    name: str
    species: Species
    age: Optional[int] = None

class Pet(BaseModel):
    id: int
    name: str
    species: str
    age: Optional[int] = None

# DRIFT 1 & 2: Missing limit validation and species enum validation
@app.get("/pets")
async def list_pets(
    limit: Optional[int] = Query(None, ge=1, le=100),
    species: Optional[str] = Query(None)
):
    # Validate species enum
    if species is not None:
        valid_species = {"dog", "cat", "bird", "fish"}
        if species not in valid_species:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid species: {species}. Must be one of: {', '.join(sorted(valid_species))}"
            )
    
    result = pets_db
    if species:
        result = [p for p in result if p["species"] == species]
    if limit:
        result = result[:limit]
    return result

# DRIFT 3, 4, 5: Missing validation, wrong status code, no enum check
@app.post("/pets", status_code=201)
async def create_pet(pet: PetCreate):
    global next_id
    
    # Validate required fields are not empty
    if not pet.name or len(pet.name.strip()) == 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid input: pet name cannot be empty"
        )
    
    if len(pet.name) > 50:
        raise HTTPException(
            status_code=400,
            detail="Invalid input: pet name cannot exceed 50 characters"
        )
    
    # Validate age if provided
    if pet.age is not None:
        if pet.age < 0 or pet.age > 50:
            raise HTTPException(
                status_code=400,
                detail="Invalid input: age must be between 0 and 50"
            )
    
    # Pydantic automatically validates that species is a valid enum value
    # If species is not in (dog, cat, bird, fish), it returns 400 automatically
    
    new_pet = {
        "id": next_id,
        "name": pet.name,
        "species": pet.species.value,
        "age": pet.age
    }
    pets_db.append(new_pet)
    next_id += 1
    return new_pet  # Should be 201!

# DRIFT 6 & 7: pet_id not typed as int, missing 404 handling
@app.get("/pets/{pet_id}")
async def get_pet(pet_id: int = Path(..., ge=1)):
    for pet in pets_db:
        if pet["id"] == pet_id:
            return pet
    raise HTTPException(status_code=404, detail="Pet not found")

# DRIFT 8 & 9: Wrong status code, missing 404 handling
@app.delete("/pets/{pet_id}", status_code=204)
async def delete_pet(pet_id: int):
    global pets_db
    pet_exists = any(p["id"] == pet_id for p in pets_db)
    if not pet_exists:
        raise HTTPException(status_code=404, detail="Pet not found")
    pets_db = [p for p in pets_db if p["id"] != pet_id]
    return {"message": "Pet deleted"}  # Should be 204!

# DRIFT 10: Undocumented endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy"}