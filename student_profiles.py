import csv
import random

# Sample data pools
first_names = [
    "Adeola", "Chidi", "Damilola", "Emeka", "Fatima", "Gbenga", "Ibrahim", "Kemi", 
    "Nneka", "Oluwaseun", "Tunde", "Zainab", "Babatunde", "Halima", "Ifeoma"
]
last_names = [
    "Adebayor", "Balogun", "Chukwu", "Danjuma", "Eze", "Fashola", "Gbadamosi", 
    "Hassan", "Kalu", "Musa", "Okafor", "Popoola", "Salami", "Usman"
]

def generate_student_csv(filename="dummy_students.csv", count=30):
    fieldnames = [
        "first_name", "last_name", "email", "date_of_birth", "gender", "address",
        "state_of_origin", "local_government", "blood_group", "genotype", "religion",
        "guardian_name", "guardian_phone", "guardian_email", "guardian_address", 
        "guardian_relationship"
    ]
    
    with open(filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        
        for i in range(1, count + 1):
            fn = random.choice(first_names)
            ln = random.choice(last_names)
            guardian_fn = random.choice(first_names)
            
            writer.writerow({
                "first_name": fn,
                "last_name": ln,
                "email": f"{fn.lower()}.{ln.lower()}{i}@example.com",
                "date_of_birth": f"2010-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
                "gender": random.choice(["Male", "Female"]),
                "address": f"{random.randint(1, 50)} School Road, Campus Estate",
                "state_of_origin": random.choice(["Lagos", "Ogun", "Oyo", "Enugu", "Kaduna"]),
                "local_government": "Central LGA",
                "blood_group": random.choice(["A+", "A-", "B+", "O+", "O-", "AB+"]),
                "genotype": random.choice(["AA", "AS", "SS"]),
                "religion": random.choice(["Christianity", "Islam"]),
                "guardian_name": f"{guardian_fn} {ln}",
                "guardian_phone": f"0803{random.randint(1000000, 9999999)}",
                "guardian_email": f"{guardian_fn.lower()}.{ln.lower()}@example.com",
                "guardian_address": f"{random.randint(1, 50)} School Road, Campus Estate",
                "guardian_relationship": random.choice(["Father", "Mother", "Guardian"])
            })
            
    print(f"Successfully generated {filename} with {count} records.")

# Run the generator
generate_student_csv("students_batch_30.csv", 30)