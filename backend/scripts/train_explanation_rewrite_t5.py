import os

from datasets import load_dataset
from transformers import (
    AutoModelForSeq2SeqLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
)


BASE_DIR = os.path.dirname(os.path.dirname(__file__))
ARTIFACT_DIR = os.path.join(BASE_DIR, "app", "data", "model_artifacts")
TRAIN_FILE = os.path.join(ARTIFACT_DIR, "explanation_rewrite_train.jsonl")
VALID_FILE = os.path.join(ARTIFACT_DIR, "explanation_rewrite_valid.jsonl")
MODEL_OUTPUT_DIR = os.path.join(ARTIFACT_DIR, "t5_small_explanation_rewriter")


def _tokenize_batch(batch, tokenizer):
    model_inputs = tokenizer(
        batch["input_text"],
        max_length=256,
        truncation=True,
    )
    labels = tokenizer(
        text_target=batch["target_text"],
        max_length=196,
        truncation=True,
    )
    model_inputs["labels"] = labels["input_ids"]
    return model_inputs


def train_model() -> None:
    if not os.path.exists(TRAIN_FILE):
        raise FileNotFoundError(
            "Training data not found. Run preprocess_explanation_rewrite.py first."
        )

    dataset = load_dataset(
        "json",
        data_files={
            "train": TRAIN_FILE,
            "validation": VALID_FILE,
        },
    )

    tokenizer = AutoTokenizer.from_pretrained("t5-small")
    model = AutoModelForSeq2SeqLM.from_pretrained("t5-small")

    tokenized = dataset.map(
        lambda batch: _tokenize_batch(batch, tokenizer),
        batched=True,
        remove_columns=["input_text", "target_text"],
    )

    args = Seq2SeqTrainingArguments(
        output_dir=MODEL_OUTPUT_DIR,
        overwrite_output_dir=True,
        num_train_epochs=3,
        per_device_train_batch_size=2,
        per_device_eval_batch_size=2,
        learning_rate=5e-5,
        weight_decay=0.01,
        logging_steps=5,
        save_strategy="epoch",
        eval_strategy="epoch",
        predict_with_generate=True,
        report_to=[],
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"],
        tokenizer=tokenizer,
        data_collator=DataCollatorForSeq2Seq(tokenizer=tokenizer, model=model),
    )

    trainer.train()
    trainer.save_model(MODEL_OUTPUT_DIR)
    tokenizer.save_pretrained(MODEL_OUTPUT_DIR)
    print(f"Saved fine-tuned model to: {MODEL_OUTPUT_DIR}")


if __name__ == "__main__":
    train_model()
