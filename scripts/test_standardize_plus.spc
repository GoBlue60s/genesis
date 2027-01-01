# Spaces Script
# Created: 2027-01-01
# Test both standard sizes, with undo and redo
Configuration file="C:/PythonProjects/genesis/data/Elections/1976/Post_1976_conf.txt"
Similarities file="C:/PythonProjects/genesis/data/Elections/1976/post_1976_los.txt" value_type="dissimilarities"
Reference points contest=['Carter', 'Ford']
Standardize size="sum_of_squares"
View distances
Undo
Standardize size="average_distance"
View distances
Undo
Redo
Center
Standardize size="average_distance"
Status
