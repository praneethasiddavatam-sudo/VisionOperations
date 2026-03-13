import math

def basic_calculations():
    print("--- Basic Math (Built-in) ---")
    
    # Addition, Subtraction, Multiplication, Division
    a, b = 10, 5
    print(f"{a} + {b} = {a + b}")
    print(f"{a} - {b} = {a - b}")
    print(f"{a} * {b} = {a * b}")
    print(f"{a} / {b} = {a / b}")
    
    # Power and square root
    print(f"\n2 to the power of 3: {math.pow(2, 3)}")
    print(f"Square root of 16: {math.sqrt(16)}")
    
    # Trigonometry (Values in radians)
    print(f"\nSine of 90 degrees: {math.sin(math.radians(90))}")
    print(f"Cosine of 0 degrees: {math.cos(math.radians(0))}")
    
    # Constants
    print(f"\nValue of Pi: {math.pi}")
    print(f"Value of Euler's number (e): {math.e}")

def advanced_calculations():
    print("\n--- Fun Math Calculations ---")
    
    # 1. Factorial
    num = 5
    print(f"Factorial of {num} is: {math.factorial(num)}")
    
    # 2. Greatest Common Divisor (GCD)
    x, y = 36, 60
    print(f"GCD of {x} and {y} is: {math.gcd(x, y)}")

    # 3. Generating a Fibonacci Sequence
    n_terms = 10
    fib = [0, 1]
    for _ in range(2, n_terms):
        fib.append(fib[-1] + fib[-2])
    print(f"First {n_terms} terms of Fibonacci sequence: {fib}")
    
    # 4. Checking if a number is prime
    check_num = 29
    is_prime = all(check_num % i != 0 for i in range(2, int(math.sqrt(check_num)) + 1))
    print(f"Is {check_num} a prime number? {'Yes' if is_prime else 'No'}")

if __name__ == "__main__":
    basic_calculations()
    advanced_calculations()
