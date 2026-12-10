import unittest
import numpy as np

from unittest.mock import Mock, patch
from smartbookstore.rag import RAGEngine


class TestSemanticRAG(unittest.TestCase):

    def setUp(self):
        self.rag = RAGEngine()

        # Sample bookstore documents
        self.docs = [
            ("catalog", "The Time Machine by H. G. Wells"),
            ("catalog", "Alice's Adventures in Wonderland"),
            ("catalog", "The War of the Worlds"),
            ("catalog", "Emma by Jane Austen")
        ]

        # Mock normalized embeddings
        self.vectors = np.array([
            [1.0, 0.0],
            [0.8, 0.6],
            [0.6, 0.8],
            [0.0, 1.0]
        ])

        self.query = np.array([1.0, 0.0])

        # Mock the embedding model to avoid downloading it
        self.rag._model = Mock()
        self.rag._model.encode.side_effect = (
            lambda text, **kwargs:
            self.vectors if isinstance(text, list)
            else self.query
        )

    def test_semantic_retrieval(self):
        # Retrieve relevant books without exact title matching
        results = self.rag._semanticSearch(
            "Travel into the distant future",
            self.docs
        )

        self.assertIn(self.docs[0], results)

    def test_similarity_ranking(self):
        # Most relevant document should appear first
        results = self.rag._semanticSearch(
            "Travel into the future",
            self.docs
        )

        self.assertEqual(results[0], self.docs[0])

    def test_similarity_threshold(self):
        # Documents below the 0.40 threshold should be excluded
        results = self.rag._semanticSearch(
            "Future civilizations",
            [self.docs[3]]
        ) if False else self.rag._semanticSearch(
            "Future civilizations",
            self.docs
        )

        self.assertNotIn(self.docs[3], results)

    def test_top_three_results(self):
        # Return no more than three relevant documents
        results = self.rag._semanticSearch(
            "Recommend a novel",
            self.docs
        )

        self.assertEqual(len(results), 3)

    def test_embedding_cache(self):
        # Repeated searches should reuse document embeddings
        self.rag._semanticSearch("First query", self.docs)
        self.rag._semanticSearch("Second query", self.docs)

        document_calls = [
            call for call in self.rag._model.encode.call_args_list
            if isinstance(call.args[0], list)
        ]

        self.assertEqual(len(document_calls), 1)

    def test_cache_refresh(self):
        # Changed documents should trigger re-indexing
        self.rag._semanticSearch("First query", self.docs)

        updated_docs = self.docs.copy()
        updated_docs[0] = (
            "catalog", "Updated Time Machine description"
        )

        self.rag._semanticSearch("Second query", updated_docs)

        document_calls = [
            call for call in self.rag._model.encode.call_args_list
            if isinstance(call.args[0], list)
        ]

        self.assertEqual(len(document_calls), 2)

    def test_empty_documents(self):
        # No documents should produce no results
        results = self.rag._semanticSearch("Recommend a book", [])

        self.assertEqual(results, [])

    def test_empty_query(self):
        # Empty input should not trigger retrieval
        is_local, results = self.rag.isLocalQuestion("")

        self.assertFalse(is_local)
        self.assertEqual(results, [])

    def test_hybrid_retrieval(self):
        # Combine lexical and semantic results without duplicates
        with patch.dict("os.environ", {
            "BOOKSTORE_SEMANTIC_RAG": "1"
        }):
            with patch.object(
                self.rag, "loadDocs", return_value=self.docs
            ):
                with patch.object(
                    self.rag,
                    "_semanticSearch",
                    return_value=[self.docs[0], self.docs[1]]
                ):
                    is_local, results = self.rag.isLocalQuestion(
                        "Time Machine"
                    )

        self.assertTrue(is_local)
        self.assertIn(self.docs[0], results)
        self.assertIn(self.docs[1], results)
        self.assertEqual(len(results), len(set(results)))

    def test_keyword_fallback(self):
        # Keyword retrieval should survive semantic model failure
        with patch.dict("os.environ", {
            "BOOKSTORE_SEMANTIC_RAG": "1"
        }):
            with patch.object(
                self.rag, "loadDocs", return_value=self.docs
            ):
                with patch.object(
                    self.rag,
                    "_semanticSearch",
                    side_effect=RuntimeError("Model unavailable")
                ):
                    is_local, results = self.rag.isLocalQuestion(
                        "Time Machine"
                    )

        self.assertTrue(is_local)
        self.assertIn(self.docs[0], results)


if __name__ == "__main__":
    unittest.main()