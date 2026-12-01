// Working ontology: an advanced concept points to each required prerequisite.
CREATE CONSTRAINT concept_id IF NOT EXISTS
FOR (n:Concept) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT question_id IF NOT EXISTS
FOR (n:Question) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT error_pattern_id IF NOT EXISTS
FOR (n:ErrorPattern) REQUIRE n.id IS UNIQUE;

// Example seed nodes. Replace or extend after reviewing the subject taxonomy.
MERGE (:Concept {id: 'math.linear_equations', name: 'Лінійні рівняння', subject: 'math'});
MERGE (:Concept {id: 'math.functions', name: 'Функції та графіки', subject: 'math'});
MATCH (advanced:Concept {id: 'math.functions'}),
      (prerequisite:Concept {id: 'math.linear_equations'})
MERGE (advanced)-[:REQUIRES {weight: 0.75}]->(prerequisite);

// Recommended relations for the full model:
// (:Subconcept)-[:SUBCLASS_OF]->(:Concept)
// (:Question)-[:ASSESSES {weight: 1.0}]->(:Concept)
// (:Question)-[:TRIGGERS {distractor: 'B'}]->(:ErrorPattern)
// (:ErrorPattern)-[:INDICATES {weight: 0.6}]->(:Concept)
// (:User)-[:MASTERY {pKnown: 0.42, modelVersion: 'bkt-v1'}]->(:Concept)
