
from rag.llm_factory import create_chat_model


# Initialize our local language model



def generate_ai_response(prompt: str) -> str:

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    llm = create_chat_model(purpose="general", temperature=0.1)
    response = llm.invoke(prompt)

    return response.content


if __name__ == "__main__":

    test_prompt = """
    You are an expert restaurant operations evaluator.

    Explain the importance of FIFO inventory management
    in a restaurant in simple terms.
    """

    print("Sending prompt to local AI model...")

    result = generate_ai_response(test_prompt)

    print("\nAI RESPONSE:")
    print(result)
