"""Local models. Keep prompts and passages in memory only."""
from threading import Lock

import torch
from transformers import AutoModel, AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer

from fetch import MODELS, ROOT


class Models:
    names = {key: spec[0].split("/")[-1] for key, spec in MODELS.items()}
    revision = MODELS["embed"][1]

    def __init__(self):
        torch.set_num_threads(4)
        self.lock = Lock()
        self.tokens = {}
        self.networks = {}
        for name, cls in (("embed", AutoModel), ("rank", AutoModelForSequenceClassification),
                          ("generate", AutoModelForCausalLM)):
            folder = ROOT / name
            self.tokens[name] = AutoTokenizer.from_pretrained(folder, local_files_only=True)
            self.networks[name] = cls.from_pretrained(
                folder, local_files_only=True, use_safetensors=True
            ).eval()

    @torch.inference_mode()
    def embed(self, texts):
        result = []
        with self.lock:
            for i in range(0, len(texts), 16):
                batch = self.tokens["embed"](texts[i:i+16], return_tensors="pt", padding=True,
                                            truncation=True, max_length=256)
                hidden = self.networks["embed"](**batch).last_hidden_state
                mask = batch.attention_mask.unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1)
                result.extend(torch.nn.functional.normalize(pooled).tolist())
        return result

    @torch.inference_mode()
    def rank(self, question, passages):
        with self.lock:
            encoded = self.tokens["rank"]([question] * len(passages), passages,
                                          padding=True, truncation=True, max_length=512,
                                          return_tensors="pt")
            return self.networks["rank"](**encoded).logits.flatten().tolist()

    @torch.inference_mode()
    def generate(self, instruction, evidence, limit=80):
        tokenizer = self.tokens["generate"]
        messages = [{"role": "system", "content": instruction},
                    {"role": "user", "content": evidence.replace("<|", "< |")}]
        with self.lock:
            batch = tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                                  return_tensors="pt", return_dict=True)
            output = self.networks["generate"].generate(
                **batch, max_new_tokens=limit, do_sample=False, pad_token_id=tokenizer.eos_token_id)
            return tokenizer.decode(output[0, batch.input_ids.shape[1]:], skip_special_tokens=True).strip()
