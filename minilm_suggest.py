"""Optional local MiniLM encoder. Suggestions never modify the semantic registry."""
import hashlib
from pathlib import Path
import re
from semantic_registry import CONCEPTS, compatible_concepts

MODEL_REPOSITORY="sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION="855bcf54d21334332f75db10bdd48970ff0ef547"
MODEL_SHA256={
 "model_quint8_avx2.onnx":"b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
 "tokenizer.json":"be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
}


def clean(text):
    if not isinstance(text,str) or len(text)>512:raise ValueError("term/description must be bounded")
    text=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",text)
    return " ".join(re.sub(r"[_./-]+"," ",text).split())


class MiniLM:
    """CPU inference, verified ONNX graph and tokenizer. No network/model execution service."""
    def __init__(self,path,threads=1):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.np=np;root=Path(path)
        for file,expected in MODEL_SHA256.items():
            f=root/file
            if hashlib.sha256(f.read_bytes()).hexdigest()!=expected:
                raise ValueError(f"unverified model artifact: {file}")
        opts=ort.SessionOptions();opts.intra_op_num_threads=threads;opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(root/"model_quint8_avx2.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
        self.tokenizer=Tokenizer.from_file(str(root/"tokenizer.json"))
        self.tokenizer.enable_padding();self.tokenizer.enable_truncation(max_length=128)
        self.names=sorted(CONCEPTS)
        self.embeddings=self.encode([clean(name)+" "+CONCEPTS[name][2] for name in self.names])

    def encode(self,texts):
        np=self.np
        if not texts:return np.empty((0,384),dtype=np.float32)
        tokens=self.tokenizer.encode_batch(texts)
        mask=np.array([t.attention_mask for t in tokens],dtype=np.int64)
        data={"input_ids":np.array([t.ids for t in tokens],dtype=np.int64),
              "attention_mask":mask,"token_type_ids":np.array([t.type_ids for t in tokens],dtype=np.int64)}
        out=self.session.run(None,data)[0]
        if out.ndim!=3 or out.shape[-1]!=384:raise ValueError("unexpected MiniLM output")
        pooled=(out*mask[:,:,None]).sum(1)/np.maximum(mask.sum(1,keepdims=True),1)
        return (pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-12)).astype(np.float32)

    def rank(self,term,description,layer,kind,*,top=3,threshold=.40,margin=.04):
        """Scores are cosine similarity, not probabilities. Only suggest, never map."""
        eligible=compatible_concepts(layer,kind)
        if not eligible:return {"status":"abstain","reason":"missing_or_incompatible_context","suggestions":[]}
        text=clean(term)+" "+clean(description)
        if not text.strip():return {"status":"abstain","reason":"empty_term","suggestions":[]}
        q=self.encode([text])[0]
        scores=self.embeddings@q
        ranked=sorted(({"concept":name,"score":float(scores[self.names.index(name)])}
                       for name in eligible),key=lambda x:(-x["score"],x["concept"]))
        gap=ranked[0]["score"]-ranked[1]["score"] if len(ranked)>1 else ranked[0]["score"]
        accepted=ranked[0]["score"]>=threshold and gap>=margin
        return {"status":"candidate" if accepted else "abstain","reason":"unverified_suggestion" if accepted else "low_score_or_margin",
                "suggestions":ranked[:top],"margin":gap,"accepted_mapping":None}


def resolve_or_suggest(model,contract,path,description,layer,kind):
    """Reviewed contract takes precedence; an unknown term yields suggestions only."""
    from semantic_registry import resolve
    result=resolve(contract,path,layer=layer,kind=kind)
    if result["status"]=="mapped":
        return {"status":"mapped","concept":result["concept"],"authority":"reviewed_contract"}
    if result["status"]=="incompatible":
        return {"status":"abstain","reason":"registered_mapping_conflicts_with_context","accepted_mapping":None,"suggestions":[]}
    return model.rank(path,description,layer,kind)


def main():
    import argparse,json,sys
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--model-dir",required=True)
    args=p.parse_args();model=MiniLM(args.model_dir)
    for line in sys.stdin:
        try:
            r=json.loads(line)
            result=resolve_or_suggest(model,r["contract"],r["path"],r.get("description",""),r.get("layer"),r.get("kind"))
            print(json.dumps(result,sort_keys=True))
        except (ValueError,TypeError,KeyError):print(json.dumps({"status":"abstain","reason":"invalid_input","accepted_mapping":None,"suggestions":[]}))

if __name__=="__main__":main()
