from llama_cpp import Llama

# Load the model once at app startup
llm = Llama(
    model_path="models/mistral-7b-instruct-v0.2.Q4_K_M.gguf",
    n_ctx=4096,
    n_gpu_layers=-1,   # uses all layers on GPU
    temperature=0.0,
    verbose=False  # ← Add this to disable logs
)

# llm = Llama(
#     model_path="models/mistral-7b-instruct-v0.2.Q4_K_M.gguf",
#     n_gpu_layers=0   # forces CPU only
# )
print("LLM loaded on CPU!")

def get_llm():
    return llm
